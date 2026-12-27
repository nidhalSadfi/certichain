// The demonstration scenario of the project brief, from registration to revocation, through the real interface.
const fs = require("node:fs");
const path = require("node:path");
const { PDFDocument } = require("pdf-lib");
const { test, expect, chromium } = require("@playwright/test");
const h = require("./helpers");

const OUTPUT = path.join(__dirname, "..", ".output");
const UNIVERSITY = "University of Kairouan";
const STUDENT = { name: "Salma Chebbi", reference: "2021-0203", email: "salma@student.test" };
const CERTIFICATE = { student: "Salma", degree: "Master of Engineering", field: "Computer Science", date: "2026-06-30", reference: "ENG-2026-014" };

test.describe.configure({ mode: "serial" });
let activationLink, certificateId, verificationUrl, diploma;

test.beforeEach(({ page }) => h.watchForErrors(page));

test("the university registers and the operator approves it", async ({ page, browser }) => {
  await h.registerUniversity(page, { name: UNIVERSITY, key: "kairouan" });
  await h.shot(page, "awaiting-approval");
  await page.goto("/university/issue");
  await expect(page.getByRole("heading", { name: "Your university is awaiting approval" })).toBeVisible();
  await h.approve(browser, UNIVERSITY);
  await page.goto("/university");
  await expect(page.getByRole("heading", { name: UNIVERSITY })).toBeVisible();
});

test("steps 1-2: the administrator signs in and registers a student", async ({ page }) => {
  await h.signIn(page, "kairouan");
  await expect(page).toHaveURL("/university");
  activationLink = await h.registerStudent(page, STUDENT);
  await expect(page.getByRole("row", { name: /Salma Chebbi/ })).toContainText("Not activated");
  await h.shot(page, "students");
});

test("steps 3-6: a diploma is issued, hashed, recorded and given a QR code", async ({ page }) => {
  await h.signIn(page, "kairouan");
  await expect(page).toHaveURL("/university");
  await h.fillCertificate(page, CERTIFICATE);
  await h.shot(page, "issue");
  await page.getByRole("button", { name: "Issue certificate" }).click();
  await expect(page.getByRole("heading", { name: "Certificate issued" })).toBeVisible();

  certificateId = await h.factOf(page, "Certificate ID").innerText();
  const hash = await h.factOf(page, "SHA-256 hash").locator(".mono").innerText();
  await expect(h.factOf(page, "Transaction")).toHaveText(/^0x[0-9a-f]{64}$/);
  const qr = await page.request.get(`/api/certificates/${certificateId}/qr/`);
  verificationUrl = h.decodeQr(await qr.body());
  expect(verificationUrl).toBe(`http://localhost:8001/verify/${certificateId}?src=qr`);
  await h.shot(page, "issued");

  await page.getByRole("link", { name: "Open certificate" }).click();
  await expect(h.factOf(page, "SHA-256 hash").locator(".mono")).toHaveText(hash); // read back from the chain
  await h.shot(page, "certificate");
});

test("step 7: the student activates the account and downloads the certificate", async ({ page }) => {
  await page.goto(activationLink);
  await page.getByLabel("New password").fill(h.PASSWORD);
  await page.getByRole("button", { name: "Save password and sign in" }).click();
  await expect(page).toHaveURL("/student");
  await expect(page.getByRole("link", { name: CERTIFICATE.degree })).toBeVisible();
  await h.shot(page, "student");

  // Follows the link with the student's session. Not clicked, because download managers intercept browser downloads.
  const response = await page.request.get(await page.getByRole("link", { name: "Download PDF" }).getAttribute("href"));
  expect(response.headers()["content-disposition"]).toContain(`attachment; filename="certificate-${certificateId}.pdf"`);
  diploma = path.join(OUTPUT, "diploma.pdf");
  fs.writeFileSync(diploma, await response.body());
  expect(fs.readFileSync(diploma).subarray(0, 5).toString()).toBe("%PDF-");

  await page.getByRole("link", { name: CERTIFICATE.degree }).click();
  await expect(page.getByRole("img", { name: /QR code/ })).toBeVisible();
  await expect(page.getByRole("button", { name: "Revoke" })).toHaveCount(0);
  await page.goto("/university"); // not a student page
  await expect(page).toHaveURL("/student");
});

test("steps 8-9: an employer scans the QR code with a camera and gets a valid result", async ({ request, baseURL }) => {
  // The QR code printed on the diploma is shown to a simulated camera.
  const { execFileSync } = require("node:child_process");
  const photo = path.join(OUTPUT, "scan.png");
  const python = path.join(__dirname, "..", "..", "backend", ".venv", process.platform === "win32" ? "Scripts/python.exe" : "bin/python");
  execFileSync(python, [
    "-c",
    "import sys,pymupdf; p=pymupdf.open(sys.argv[1])[0]; p.get_pixmap(clip=pymupdf.Rect(680,420,788,528),dpi=300).save(sys.argv[2])",
    diploma,
    photo,
  ]);
  const video = path.join(OUTPUT, "camera.y4m");
  h.writeCameraVideo(fs.readFileSync(photo), video);
  const browser = await chromium.launch({
    channel: process.env.E2E_BROWSER || "msedge",
    args: ["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream", `--use-file-for-fake-video-capture=${video}`],
  });
  try {
    const context = await browser.newContext({ baseURL, permissions: ["camera"] });
    const page = await context.newPage();
    await page.goto("/verify");
    await page.getByRole("button", { name: "Start camera" }).click();
    await expect(page.getByRole("heading", { name: "Valid certificate" })).toBeVisible();
    await expect(page).toHaveURL(`/verify/${certificateId}?src=qr`);
    await expect(page.getByText("Salma C.")).toBeVisible();
    await expect(page.locator("body")).not.toContainText("Chebbi");
  } finally {
    await browser.close();
  }
});

test("the QR code can also be read from an image, and the ID typed by hand", async ({ page }) => {
  await page.goto("/verify");
  await h.shot(page, "verify");
  await page.getByLabel("Read from an image").setInputFiles(path.join(OUTPUT, "scan.png"));
  await expect(page.getByRole("heading", { name: "Valid certificate" })).toBeVisible();

  await page.goto("/verify");
  await page.getByLabel("Certificate ID").fill("hello");
  await page.getByRole("button", { name: "Verify certificate" }).click();
  await expect(page.getByText("This is not a certificate ID.")).toBeVisible();
  await page.getByLabel("Certificate ID").fill(certificateId.replaceAll("-", "").toUpperCase());
  await page.getByRole("button", { name: "Verify certificate" }).click();
  await expect(page.getByRole("heading", { name: "Valid certificate" })).toBeVisible();
});

test("tampering: the genuine PDF passes, an edited one is detected", async ({ page }) => {
  await page.goto(verificationUrl);
  await page.locator("#verify-document").setInputFiles(diploma);
  await expect(page.getByText("The document you uploaded is identical")).toBeVisible();
  await h.shot(page, "result-valid");

  const document = await PDFDocument.load(fs.readFileSync(diploma));
  document.getPage(0).drawText("with highest honours", { x: 340, y: 190, size: 14 });
  await page.locator("#verify-document").setInputFiles({
    name: "diploma-edited.pdf",
    mimeType: "application/pdf",
    buffer: Buffer.from(await document.save()),
  });
  await expect(page.getByRole("heading", { name: "Modified document" })).toBeVisible();
  await expect(page.locator(".fingerprint .differs").first()).toBeVisible();
  await h.shot(page, "result-modified");
});

test("an unknown certificate is not found", async ({ page }) => {
  await page.goto("/verify/00000000-0000-4000-8000-000000000000");
  await expect(page.getByRole("heading", { name: "Certificate not found" })).toBeVisible();
  await h.shot(page, "result-not-found");
});

test("steps 10-12: after revocation the employer sees a revoked certificate", async ({ page }) => {
  await h.signIn(page, "kairouan");
  await expect(page).toHaveURL("/university");
  await page.goto(`/certificates/${certificateId}`);
  await page.getByRole("button", { name: "Revoke", exact: true }).click();
  await page.getByLabel("Reason").fill("Grades were entered for the wrong student");
  await page.getByRole("button", { name: "Revoke certificate" }).click();
  await expect(page.getByText(/^Revoked on/)).toBeVisible();

  await page.goto("/university/history");
  await expect(page.getByRole("row", { name: /ENG-2026-014/ })).toHaveCount(2);
  await h.shot(page, "history");
  await page.goto("/university");
  await expect(page.getByRole("group", { name: "Checks per day" })).toBeVisible();
  await h.shot(page, "dashboard");
  await page.goto("/university/certificates");
  await page.getByLabel("Status").selectOption("REVOKED");
  await expect(page.getByRole("row", { name: /Salma/ })).toHaveCount(1);
  await page.getByLabel("Search").fill("nobody");
  await expect(page.getByText("No certificate matches these filters.")).toBeVisible();

  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL("/");
  await page.goto(verificationUrl);
  await expect(page.getByRole("heading", { name: "Revoked certificate" })).toBeVisible();
  await expect(page.locator("body")).not.toContainText("wrong student");
  await page.locator("#verify-document").setInputFiles(diploma);
  await expect(page.getByRole("heading", { name: "Document checked" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Revoked certificate" })).toBeVisible();
  await h.shot(page, "result-revoked");
});
