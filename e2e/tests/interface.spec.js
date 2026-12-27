// Forms, access to pages, uploads, the browser wallet, and small screens.
const path = require("node:path");
require("dotenv").config({ path: path.join(__dirname, "..", "..", ".env"), quiet: true });
const { PDFDocument } = require("pdf-lib");
const { ethers } = require("ethers");
const { test, expect } = require("@playwright/test");
const h = require("./helpers");

test.describe.configure({ mode: "serial" });
test.beforeEach(({ page }) => h.watchForErrors(page));

const UNIVERSITY = "University of Monastir";
const provider = new ethers.JsonRpcProvider("http://127.0.0.1:8546", 1337, { staticNetwork: true });
const wallet = ethers.Wallet.createRandom().connect(provider);

/** Stands in for MetaMask: same interface, real signatures, real transactions on the test chain. */
async function installWallet(page, state) {
  await page.exposeFunction("walletRequest", async ({ method, params }) => {
    state.calls.push(method);
    if (method === "eth_requestAccounts") return [wallet.address.toLowerCase()];
    if (method === "eth_chainId") return "0x539";
    if (method === "eth_sendTransaction") {
      if (state.decline) return { error: { code: 4001, message: "User rejected the request." } };
      const { to, data, gas } = params[0];
      return (await wallet.sendTransaction({ to, data, gasLimit: gas })).hash;
    }
    throw new Error(`Unexpected wallet call ${method}`);
  });
  await page.addInitScript(() => {
    window.ethereum = {
      request: async (call) => {
        const answer = await window.walletRequest(call);
        if (answer?.error) throw answer.error;
        return answer;
      },
    };
  });
}

test("sign-in and registration explain what is wrong", async ({ page }) => {
  await page.goto("/login");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.locator(".invalid-feedback")).toHaveCount(2);
  await page.getByLabel("Username or email").fill("nobody");
  await page.getByLabel("Password").fill("wrong-password");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("alert")).toContainText("incorrect");

  await page.goto("/register");
  await h.shot(page, "register");
  await page.getByLabel("University name").fill("Test");
  await page.getByLabel("Registration number").fill("X");
  await page.getByLabel("Official email").fill("x@x.test");
  await page.getByLabel("Username").fill("xx");
  await page.getByLabel("Password").fill("password12");
  await page.getByRole("button", { name: "Register university" }).click();
  await expect(page.getByText("This password is too common.")).toBeVisible();
});

test("private pages ask visitors to sign in", async ({ page }) => {
  for (const address of ["/university", "/university/issue", "/student", "/profile"]) {
    await page.goto(address);
    await expect(page).toHaveURL(`/login?next=${encodeURIComponent(address)}`);
  }
});

test("a sign-in link never leads to another site", async ({ page, browser }) => {
  await installWallet(page, { calls: [] });
  await h.registerUniversity(page, { name: UNIVERSITY, key: "monastir", wallet: wallet.address });
  const fund = ethers.HDNodeWallet.fromPhrase(process.env.GANACHE_MNEMONIC, undefined, "m/44'/60'/0'/0/1").connect(provider);
  await (await fund.sendTransaction({ to: wallet.address, value: ethers.parseEther("5") })).wait();
  await h.approve(browser, UNIVERSITY);
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL("/");
  await page.goto("/login?next=//evil.example/");
  await page.getByLabel("Username or email").fill("monastir");
  await page.getByLabel("Password").fill(h.PASSWORD);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL("/university");
});

test("a university issues its own PDF and revokes it with its own wallet", async ({ page }) => {
  const state = { calls: [], decline: true };
  await installWallet(page, state);
  await h.signIn(page, "monastir");
  await expect(page).toHaveURL("/university");
  await h.registerStudent(page, { name: "Hedi Mansour", reference: "M-1", email: "hedi@student.test" });
  await h.fillCertificate(page, { student: "Hedi", degree: "Bachelor of Science", field: "Physics", date: "2025-07-01", reference: "SCI-1" });

  await page.getByLabel("Upload our own PDF").check();
  await page.getByLabel("Certificate PDF").setInputFiles({ name: "x.pdf", mimeType: "application/pdf", buffer: Buffer.from("not a pdf") });
  await page.getByRole("button", { name: "Issue certificate" }).click();
  await expect(page.getByText("This is not a PDF file.")).toBeVisible();

  const document = await PDFDocument.create();
  document.addPage().drawText("University of Monastir diploma");
  await page.getByLabel("Certificate PDF").setInputFiles({ name: "diploma.pdf", mimeType: "application/pdf", buffer: Buffer.from(await document.save()) });
  await page.getByRole("button", { name: "Issue certificate" }).click();
  await expect(page.getByText("You declined the request in your wallet.")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Saved, but not on the blockchain yet" })).toBeVisible();

  state.decline = false;
  await page.getByRole("link", { name: "Open certificate" }).click();
  await page.getByRole("button", { name: "Register on the blockchain" }).click();
  await expect(h.factOf(page, "Issuer wallet")).toHaveText(wallet.address);
  expect(state.calls).toContain("eth_sendTransaction");

  await page.getByRole("button", { name: "Revoke", exact: true }).click();
  await page.getByLabel("Reason").fill("Test revocation");
  await page.getByRole("button", { name: "Revoke certificate" }).click();
  await expect(page.getByText(/^Revoked on/)).toBeVisible();
});

test("names are shown as text, never run as code", async ({ page }) => {
  await h.signIn(page, "monastir");
  await expect(page).toHaveURL("/university");
  const name = '<img src=x onerror="document.title=1">';
  await h.registerStudent(page, { name, reference: "M-2", email: "xss@student.test" });
  await expect(page.getByText(name, { exact: true })).toBeVisible();
  await expect(page).toHaveTitle("Students | CertiChain");
});

test("profile: name and password can be changed", async ({ page }) => {
  await h.signIn(page, "monastir");
  await expect(page).toHaveURL("/university");
  await page.goto("/profile");
  await expect(page.getByText(wallet.address)).toBeVisible();
  await page.getByLabel("First name").fill("Leila");
  await page.getByRole("button", { name: "Save name" }).click();
  await expect(page.getByText("Name saved")).toBeVisible();
  await page.getByLabel("Current password").fill("not-this-one");
  await page.getByLabel("New password").fill("Another-Pass-77");
  await page.getByRole("button", { name: "Change password" }).click();
  await expect(page.getByText("This is not your current password.")).toBeVisible();
  await h.shot(page, "profile");
});

test("the landing demo reacts to a changed letter", async ({ page }) => {
  await page.goto("/");
  await expect(page.locator("#demo-verdict")).toContainText("Identical");
  await h.shot(page, "landing");
  await page.getByLabel("Grade on the sample diploma").fill("Goad");
  await expect(page.locator("#demo-verdict")).toContainText("Modified");
});

for (const [name, width, height] of [["phone", 375, 812], ["tablet", 768, 1024]]) {
  test(`pages fit a ${name} without sideways scrolling`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    const fits = async (address) => {
      await page.goto(address);
      await page.waitForLoadState("networkidle");
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
      expect(overflow, address).toBeLessThanOrEqual(0);
      if (name === "phone") await h.shot(page, `phone${address.replace(/[0-9a-f-]{36}/, "id").replaceAll("/", "-").replace(/-$/, "-landing")}`);
    };
    for (const address of ["/", "/login", "/register", "/verify"]) await fits(address);
    await h.signIn(page, "monastir");
    await expect(page).toHaveURL("/university");
    for (const address of ["/university", "/university/issue", "/university/certificates", "/university/students", "/university/history", "/profile"]) await fits(address);
    await page.goto("/university/certificates");
    await page.getByRole("link", { name: "Hedi Mansour" }).click();
    await expect(page.getByRole("heading", { name: "Share and verify" })).toBeVisible();
    const id = page.url().split("/").pop();
    await fits(`/certificates/${id}`);
    await fits(`/verify/${id}`);
  });
}
