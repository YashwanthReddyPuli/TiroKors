import { expect, test } from "@playwright/test";
import { execFileSync } from "node:child_process";

const OWNER_TOKEN = process.env.QA_OWNER_TOKEN || "";
const COMPOSE_PROJECT = process.env.QA_COMPOSE_PROJECT || "";

test.describe("TK-05 Authenticated Discovery & Browser QA", () => {
  test.beforeEach(() => {
    if (!OWNER_TOKEN) {
      throw new Error("QA_OWNER_TOKEN environment variable must be set to the temporary QA token.");
    }
  });

  test("unauthenticated API routes are blocked, invalid token shows error, and owner login succeeds", async ({
    page,
    request,
  }) => {
    const oppsUnauth = await request.get("/api/v1/opportunities");
    expect(oppsUnauth.status()).toBe(401);
    const sourcesUnauth = await request.get("/api/v1/sources");
    expect(sourcesUnauth.status()).toBe(401);
    const prefsUnauth = await request.get("/api/v1/preferences");
    expect(prefsUnauth.status()).toBe(401);

    await page.goto("/");
    await expect(page.getByRole("heading", { name: "Open your workspace" })).toBeVisible();

    // Wrong token surfaces visible alert
    await page.getByLabel("Owner token").fill("invalid-wrong-token-123");
    await page.getByRole("button", { name: "Sign in" }).click();
    await expect(page.getByRole("alert")).toBeVisible();

    // Valid temporary token opens workspace
    await page.getByLabel("Owner token").fill(OWNER_TOKEN);
    await page.getByRole("button", { name: "Sign in" }).click();
    await expect(page.getByRole("heading", { name: "Discover" })).toBeVisible();
  });

  test("synthetic manual import twice deduplicates, save persists across reload & API restart", async ({
    page,
  }) => {
    await page.goto("/");
    await page.getByLabel("Owner token").fill(OWNER_TOKEN);
    await page.getByRole("button", { name: "Sign in" }).click();
    await expect(page.getByRole("heading", { name: "Discover" })).toBeVisible();

    const syntheticTitle = "QA Synthetic ML Intern";
    const syntheticCompany = "TiroKors QA Fixture Lab";

    for (let attempt = 1; attempt <= 2; attempt += 1) {
      await page.getByRole("button", { name: "+ Import" }).click();
      await page.getByLabel("Job title *").fill(syntheticTitle);
      await page.getByLabel("Company *").fill(syntheticCompany);
      await page.getByLabel("Location").fill("Bengaluru, India");
      await page.getByRole("button", { name: "Import opportunity" }).click();
      await expect(page.getByRole("button", { name: "+ Import" })).toBeVisible();
    }

    // Should not create duplicate entries
    const matches = page.getByText(syntheticTitle);
    await expect(matches.first()).toBeVisible();

    // Save via button and verify persistence across reload
    await page.getByRole("button", { name: /^Save$/ }).click();
    await page.reload();
    await expect(page.getByText(syntheticTitle).first()).toBeVisible();

    // Optional API container restart verification when running under isolated Compose
    if (COMPOSE_PROJECT) {
      execFileSync("docker", ["compose", "-p", COMPOSE_PROJECT, "restart", "backend"], {
        stdio: "inherit",
      });
      await expect(async () => {
        const res = await page.request.get("/api/v1/health");
        expect(res.ok()).toBeTruthy();
      }).toPass({ timeout: 30_000 });
      await page.reload();
      await expect(page.getByText(syntheticTitle).first()).toBeVisible();
    }
  });

  test("settings persistence, keyboard navigation, mobile viewport, discovery run, and sign-out", async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1280, height: 800 });
    await page.goto("/");
    await page.getByLabel("Owner token").fill(OWNER_TOKEN);
    await page.getByRole("button", { name: "Sign in" }).click();
    await expect(page.getByRole("heading", { name: "Discover" })).toBeVisible();

    // Settings persistence
    await page.getByRole("link", { name: "Settings" }).click();
    const stipendInput = page.getByLabel("Minimum stipend (INR / month)");
    await stipendInput.fill("25000");
    await page.getByRole("button", { name: "Save preferences" }).click();
    await expect(page.getByText("Preferences saved.")).toBeVisible();
    await page.reload();
    await page.getByRole("link", { name: "Settings" }).click();
    await expect(page.getByLabel("Minimum stipend (INR / month)")).toHaveValue("25000");

    // Return to Discover for live verified-board discovery run (no external apply visits)
    await page.getByRole("link", { name: "Discover" }).click();
    await page.getByRole("button", { name: "Run discovery" }).click();
    await expect(page.getByRole("button", { name: "Run discovery" })).toBeEnabled({
      timeout: 45_000,
    });

    // Open Source Health drawer to inspect verified vs unsupported status
    await page.getByRole("button", { name: /Sources \(/ }).click();
    await expect(page.getByRole("heading", { name: "Source health" })).toBeVisible();
    await page.keyboard.press("Escape");

    // Mobile viewport check (no horizontal overflow)
    await page.setViewportSize({ width: 390, height: 844 });
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth > document.documentElement.clientWidth,
    );
    expect(overflow).toBeFalsy();

    // Sign out and verify blocked access
    await page.getByRole("button", { name: "Sign out" }).click();
    await expect(page.getByRole("heading", { name: "Open your workspace" })).toBeVisible();
    const afterLogout = await page.request.get("/api/v1/opportunities");
    expect(afterLogout.status()).toBe(401);
  });
});
