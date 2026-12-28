import { expect, test } from "@playwright/test";

const BOOTSTRAP_SECRET = process.env.QA_OWNER_TOKEN || process.env.QA_BOOTSTRAP_SECRET || "";
const TEST_PASSWORD = process.env.QA_TEST_PASSWORD || "synthetic-owner-passphrase-2026";
const NEW_PASSWORD = TEST_PASSWORD + "-changed";

test.describe("TK-29 Password Authentication & Security E2E", () => {
  test.beforeEach(() => {
    if (!BOOTSTRAP_SECRET) {
      throw new Error("QA_OWNER_TOKEN or QA_BOOTSTRAP_SECRET must be set.");
    }
  });

  test("first-time setup, password login, recovery, and Settings Security", async ({ page }) => {
    await page.goto("/");

    const setupH = page.getByRole("heading", { name: /Set up owner password|Migrate to password login/i });
    let recovery = "";
    const loginH = page.getByRole("heading", { name: /Sign in to TiroKors/i });
    await setupH.or(loginH).waitFor({ timeout: 15000 });

    if (await setupH.isVisible()) {
      await page.locator("#bootstrap-secret").fill(BOOTSTRAP_SECRET);
      await page.locator("#setup-password").fill(TEST_PASSWORD);
      await page.locator("#setup-confirm").fill(TEST_PASSWORD);
      await page.getByRole("button", { name: /Create password/i }).click();

      await expect(page.getByRole("heading", { name: "Save recovery codes" })).toBeVisible();
      const codes = page.locator(".recovery-code-item");
      await expect(codes).toHaveCount(8);
      const previous = await codes.first().innerText();
      await page.reload();
      await page.locator("#bootstrap-secret").fill(BOOTSTRAP_SECRET);
      await page.locator("#setup-password").fill(TEST_PASSWORD);
      await page.locator("#setup-confirm").fill(TEST_PASSWORD);
      await page.getByRole("button", { name: "Replace unconfirmed codes" }).click();
      await expect(codes).toHaveCount(8);
      recovery = await codes.first().innerText();
      if (previous === recovery) throw new Error("Recovery codes did not rotate");
      await page.getByLabel("I have stored these recovery codes securely").check();
      await page.getByRole("button", { name: "Complete setup" }).click();
    } else {
      await page.locator("#login-password").fill(TEST_PASSWORD);
      await page.getByRole("button", { name: "Sign in" }).click();
    }

    await expect(page.getByRole("heading", { name: "Discover" })).toBeVisible();

    // Open Settings -> Security via deep link
    await page.goto("/#settings/security");
    await expect(page.getByRole("region", { name: "Account security overview" })).toBeVisible();
    await expect(page.getByRole("region", { name: "Active sessions" })).toBeVisible();
    await expect(page.getByRole("region", {name:"Active sessions"}).getByText("Current session")).toBeVisible();

    // Change password
    await page.locator("#sec-current-pw").fill(TEST_PASSWORD);
    await page.getByLabel("New password", { exact: true }).fill(NEW_PASSWORD);
    await page.getByLabel("Confirm new password", { exact: true }).fill(NEW_PASSWORD);
    await page.getByRole("button", { name: "Update password" }).click();
    await expect(page.getByText(/Password updated/i)).toBeVisible();
    await page.getByRole("button", { name: "Sign out", exact: true }).click();
    await expect(loginH).toBeVisible();
    await page.locator("#login-password").fill(NEW_PASSWORD);
    await page.getByRole("button", { name: "Sign in", exact: true }).click();
    await expect(page.getByRole("region", { name: "Active sessions" })).toBeVisible();
    if (!recovery) throw new Error("Use a fresh disposable auth database");
    const second = await page.context().browser()!.newContext({
      baseURL: process.env.QA_BASE_URL || "http://127.0.0.1:8080",
      viewport: { width: 390, height: 844 },
    });
    try {
      const mobile = await second.newPage();
      await mobile.goto("/");
      await mobile.getByRole("button", {name:"Use a recovery code"}).click();
      await mobile.locator("#recovery-code").fill(recovery);
      await mobile.locator("#recover-password").fill(TEST_PASSWORD);
      await mobile.locator("#recover-confirm").fill(TEST_PASSWORD);
      await mobile.getByRole("button", {name:"Reset password"}).click();
      await expect(mobile.getByRole("heading", {name:"Discover"})).toBeVisible();
      expect((await page.request.get("/api/v1/preferences")).status()).toBe(401);
      const replay = await page.request.post("/api/v1/auth/recovery/redeem", {
        headers: {"X-TiroKors":"1"},
        data: {recovery_code:recovery,new_password:NEW_PASSWORD,confirm_password:NEW_PASSWORD},
      });
      expect(replay.status()).toBe(401);
    } finally {
      await second.close();
    }
  });
});
