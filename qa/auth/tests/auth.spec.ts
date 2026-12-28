import { expect, test } from "@playwright/test";

const BOOTSTRAP_SECRET = process.env.QA_OWNER_TOKEN || process.env.QA_BOOTSTRAP_SECRET || "";
const TEST_PASSWORD = process.env.QA_TEST_PASSWORD || "synthetic-owner-passphrase-2026";
const NEW_PASSWORD = "updated-synthetic-passphrase-2026";

test.describe("TK-29 Password Authentication & Security E2E", () => {
  test.beforeEach(() => {
    if (!BOOTSTRAP_SECRET) {
      throw new Error("QA_OWNER_TOKEN or QA_BOOTSTRAP_SECRET must be set.");
    }
  });

  test("first-time setup, password login, recovery, and Settings Security", async ({ page }) => {
    await page.goto("/");

    const setupH = page.getByRole("heading", { name: /Set up owner password|Migrate to password login/i });
    const loginH = page.getByRole("heading", { name: /Sign in to TiroKors/i });
    await setupH.or(loginH).waitFor({ timeout: 15000 });

    if (await setupH.isVisible()) {
      await page.locator("#bootstrap-secret").fill(BOOTSTRAP_SECRET);
      await page.locator("#setup-password").fill(TEST_PASSWORD);
      await page.locator("#setup-confirm").fill(TEST_PASSWORD);
      await page.getByRole("button", { name: /Create password/i }).click();

      await expect(page.getByRole("heading", { name: "Save recovery codes" })).toBeVisible();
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
    await expect(page.getByText("Current session")).toBeVisible();

    // Change password
    await page.locator("#sec-current-pw").fill(TEST_PASSWORD);
    await page.getByLabel("New password", { exact: true }).fill(NEW_PASSWORD);
    await page.getByLabel("Confirm new password", { exact: true }).fill(NEW_PASSWORD);
    await page.getByRole("button", { name: "Update password" }).click();
    await expect(page.getByText(/Password updated/i)).toBeVisible();
  });
});
