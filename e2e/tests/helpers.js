const fs = require("node:fs");
const path = require("node:path");
const jsQR = require("jsqr");
const { PNG } = require("pngjs");
const { expect } = require("@playwright/test");

const PASSWORD = process.env.E2E_PASSWORD;
const SCREENSHOTS = path.join(__dirname, "..", "..", "docs", "screenshots");

async function shot(page, name) {
  if (process.env.E2E_SCREENSHOTS !== "1") return;
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(300);
  await page.screenshot({ path: path.join(SCREENSHOTS, `${name}.png`), fullPage: true });
}

/** Fails the test on any script error or anything blocked by the content security policy. */
function watchForErrors(page) {
  page.on("pageerror", (error) => {
    throw error;
  });
  page.on("console", (message) => {
    if (message.type() === "error" && !message.text().startsWith("Failed to load resource")) throw new Error(message.text());
  });
}

async function signIn(page, login) {
  await page.goto("/login");
  await page.getByLabel("Username or email").fill(login);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Sign in" }).click();
}

async function registerUniversity(page, { name, key, wallet }) {
  await page.goto("/register");
  await page.getByLabel("University name").fill(name);
  await page.getByLabel("Registration number").fill(`TN-${key}`);
  await page.getByLabel("Official email").fill(`registrar@${key}.test`);
  if (wallet) {
    await page.getByLabel("We do, with our own MetaMask wallet").check();
    await page.getByRole("button", { name: "Use my MetaMask account" }).click();
    await expect(page.getByLabel("Wallet address")).toHaveValue(new RegExp(wallet, "i"));
  }
  await page.getByLabel("Username").fill(key);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Register university" }).click();
  await expect(page.getByRole("heading", { name: "Your university is awaiting approval" })).toBeVisible();
}

/** The platform operator approves a university in the admin site. */
async function approve(browser, name) {
  const context = await browser.newContext();
  const page = await context.newPage();
  await page.goto("/admin/login/?next=/admin/universities/university/");
  await page.getByLabel("Username").fill("operator");
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Log in" }).click();
  await page.getByRole("row", { name: new RegExp(name) }).getByRole("checkbox").check();
  await page.locator("select[name=action]").selectOption({ label: "Approve and authorize the wallet on the blockchain" });
  await page.getByRole("button", { name: "Go" }).click();
  await expect(page.getByText(`${name}: approved.`)).toBeVisible();
  await context.close();
}

async function registerStudent(page, { name, reference, email }) {
  await page.goto("/university/students");
  await page.getByLabel("Full name").fill(name);
  await page.getByLabel("Student ID").fill(reference);
  await page.getByLabel("Email", { exact: true }).fill(email);
  await page.getByRole("button", { name: "Register student" }).click();
  const link = page.getByRole("button", { name: "Copy activation link" });
  await expect(link).toBeVisible();
  return link.getAttribute("data-link");
}

async function fillCertificate(page, { student, degree, field, date, reference }) {
  await page.goto("/university/issue");
  await page.getByLabel("Find the student").fill(student);
  await expect(page.getByLabel("Student", { exact: true })).toHaveValue(/\d+/);
  await page.getByLabel("Degree or diploma title").fill(degree);
  await page.getByLabel("Field of study").fill(field);
  await page.getByLabel("Graduation date").fill(date);
  await page.getByLabel("Certificate reference number").fill(reference);
}

const factOf = (page, label) => page.locator("dt", { hasText: label }).first().locator("xpath=following-sibling::dd[1]");

function decodeQr(buffer) {
  const image = PNG.sync.read(buffer);
  return jsQR(new Uint8ClampedArray(image.data), image.width, image.height)?.data;
}

/** Writes a still image as an uncompressed video, which the browser can use in place of a camera. */
function writeCameraVideo(buffer, file, width = 640, height = 480) {
  const image = PNG.sync.read(buffer);
  const scale = Math.min(width / image.width, height / image.height);
  const left = (width - image.width * scale) / 2;
  const top = (height - image.height * scale) / 2;
  const luma = Buffer.alloc(width * height, 235);
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      const sx = Math.floor((x - left) / scale);
      const sy = Math.floor((y - top) / scale);
      if (sx >= 0 && sy >= 0 && sx < image.width && sy < image.height && image.data[(sy * image.width + sx) * 4] < 128) luma[y * width + x] = 16;
    }
  }
  const frame = Buffer.concat([Buffer.from("FRAME\n"), luma, Buffer.alloc((width * height) / 2, 128)]);
  fs.writeFileSync(file, Buffer.concat([Buffer.from(`YUV4MPEG2 W${width} H${height} F10:1 Ip A1:1 C420\n`), ...Array(10).fill(frame)]));
}

module.exports = {
  PASSWORD, shot, watchForErrors, signIn, registerUniversity, approve, registerStudent, fillCertificate, factOf, decodeQr, writeCameraVideo,
};
