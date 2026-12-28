import type { Page } from "@playwright/test";

const DEFAULT_QA_PASSWORD = process.env.QA_TEST_PASSWORD || "tirokors-qa-passphrase-2026";

export async function signInWithPassword(page: Page, bootstrapSecret: string): Promise<string> {
  await page.goto("/");
  const setupHeading = page.getByRole("heading", { name: /Set up owner password|Migrate to password login/i });
  const loginHeading = page.getByRole("heading", { name: /Sign in to TiroKors/i });

  await setupHeading.or(loginHeading).waitFor({ timeout: 15000 });
  if (await setupHeading.isVisible()) {
    await page.locator("#bootstrap-secret").fill(bootstrapSecret);
    await page.locator("#setup-password").fill(DEFAULT_QA_PASSWORD);
    await page.locator("#setup-confirm").fill(DEFAULT_QA_PASSWORD);
    await page.getByRole("button", { name: /Create password/i }).click();
    await page.getByRole("heading", { name: "Save recovery codes" }).waitFor({ timeout: 10000 });
    await page.getByLabel("I have stored these recovery codes securely").check();
    await page.getByRole("button", { name: "Complete setup" }).click();
  } else {
    await page.locator("#login-password").fill(DEFAULT_QA_PASSWORD);
    await page.getByRole("button", { name: "Sign in" }).click();
  }
  return DEFAULT_QA_PASSWORD;
}
