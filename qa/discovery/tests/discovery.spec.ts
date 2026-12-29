import { expect, test } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { signInWithPassword } from "./authHelper";

const OWNER_TOKEN = process.env.QA_OWNER_TOKEN || "";
const COMPOSE_PROJECT = process.env.QA_COMPOSE_PROJECT || "";
const COMPOSE_ENV_FILE = process.env.QA_ENV_FILE || "";

test.describe("TK-05 Authenticated Discovery & Browser QA", () => {
  test.beforeEach(() => {
    if (!OWNER_TOKEN) {
      throw new Error("QA_OWNER_TOKEN environment variable must be set to the temporary QA token.");
    }
  });

  test("unauthenticated API routes are blocked, invalid password shows error, and owner login succeeds", async ({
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
    await expect(
      page.getByRole("heading", { name: /Sign in to TiroKors|Set up owner password|Migrate to password login/i }),
    ).toBeVisible();

    const pw = await signInWithPassword(page, OWNER_TOKEN);
    await expect(page.getByRole("heading", { name: "Discover" })).toBeVisible();

    // Sign out and verify invalid password surfaces visible alert
    await page.getByRole("button", { name: "Sign out" }).click();
    await expect(page.getByRole("heading", { name: "Sign in to TiroKors" })).toBeVisible();
    await page.locator("#login-password").fill("invalid-wrong-password-123");
    await page.getByRole("button", { name: "Sign in" }).click();
    await expect(page.getByRole("alert")).toBeVisible();

    await page.locator("#login-password").fill(pw);
    await page.getByRole("button", { name: "Sign in" }).click();
    await expect(page.getByRole("heading", { name: "Discover" })).toBeVisible();
  });

  test("synthetic manual import twice deduplicates, save persists across reload & API restart", async ({
    page,
  }) => {
    await signInWithPassword(page, OWNER_TOKEN);
    await expect(page.getByRole("heading", { name: "Discover" })).toBeVisible();

    const syntheticTitle = "QA Synthetic ML Intern";
    const syntheticCompany = "TiroKors QA Fixture Lab";

    for (let attempt = 1; attempt <= 2; attempt += 1) {
      await page.getByRole("button", { name: /^Import$/ }).click();
      await page.getByLabel("Role title *").fill(syntheticTitle);
      await page.getByLabel("Company *").fill(syntheticCompany);
      await page.getByLabel("Location").fill("Bengaluru, India");
      const modal = page.getByRole("dialog", {name: "Import opportunity"});
      await expect(modal.getByLabel("Role title *")).toHaveValue(syntheticTitle);
      await expect(modal.getByLabel("Company *")).toHaveValue(syntheticCompany);
      await expect(modal.getByLabel("Location")).toHaveValue("Bengaluru, India");
      const [response] = await Promise.all([
        page.waitForResponse(res=>res.url().endsWith("/opportunities/import"), {timeout:15000}),
        modal.getByRole("button", { name: "Import listing" }).click()
      ]);
      expect(response.status()).toBe(201);
      await expect(page.getByRole("heading", { name: "Import opportunity" })).toBeHidden();
    }

    // Should not create duplicate entries in the opportunity list
    await expect(page.getByRole("option", { name: new RegExp(syntheticTitle) })).toHaveCount(1);

    // Save and verify persistence across reload
    await page.getByRole("option", {name:new RegExp(syntheticTitle)}).click();
    await page.getByRole("button", { name: /^Save$/ }).click();
    await expect(page.getByRole("button", { name: /^Saved$/ })).toBeVisible();
    await page.reload();
    await expect(page.getByText(syntheticTitle).first()).toBeVisible();

    // API container restart verification on Linux/Windows under isolated Compose
    if (COMPOSE_PROJECT) {
      const args = ["compose", "-p", COMPOSE_PROJECT];
      if (COMPOSE_ENV_FILE) {
        args.push("--env-file", COMPOSE_ENV_FILE);
      }
      args.push("restart", "backend");
      execFileSync("docker", args, { stdio: "inherit" });

      await expect(async () => {
        const res = await page.request.get("/api/v1/health");
        expect(res.ok()).toBeTruthy();
      }).toPass({ timeout: 30_000 });
      await page.reload();
      await expect(page.getByText(syntheticTitle).first()).toBeVisible();
    }
  });

  test("settings persistence, keyboard navigation, mobile viewport, and sign-out", async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1280, height: 800 });
    await signInWithPassword(page, OWNER_TOKEN);
    await expect(page.getByRole("heading", { name: "Discover" })).toBeVisible();

    // Settings persistence (using redesigned Settings secondary sections)
    await page.getByRole("link", { name: "Settings" }).click();
    await page.getByRole("button", { name: "Appearance" }).click();
    for (const theme of ["Dark", "Light"]) {
      const choice = page.getByRole("button", { name: theme, exact: true });
      await choice.click();
      await expect(choice).toHaveAttribute("aria-pressed", "true");
      await expect(page.locator("html")).toHaveAttribute("data-theme", theme.toLowerCase());
    }
    await page.getByRole("button", { name: "Advanced" }).click();
    const worker = page.getByRole("region", {name:"Worker configuration"});
    await expect(worker).toContainText("Scheduled discovery");
    await expect(worker).toContainText("Missing bot token or chat ID");
    await expect(worker).toContainText("Missing SMTP settings or owner email");
    await page.getByRole("button", { name: "AI provider" }).click();
    await page.getByRole("button", { name: "Gemini", exact: true }).click();
    await expect(page.getByRole("button", { name: "Gemini", exact: true })).toHaveAttribute("aria-pressed", "true");
    await expect(page.getByLabel("AI model", {exact:true})).toHaveAttribute("placeholder","gemini-3.5-flash-lite");
    await page.getByRole("button", { name: "Ollama", exact: true }).click();
    await expect(page.getByRole("button", { name: "Ollama", exact: true })).toHaveAttribute("aria-pressed", "true");
    await page.getByRole("button", { name: "Roles and skills" }).click();
    await expect(page.getByRole("button",{name:"CS only", exact:true})).toHaveAttribute("aria-pressed","true");
    await page.getByRole("button",{name:"Quant only"}).click();
    await page.getByRole("button", { name: "Discovery" }).click();
    const locations = page.getByLabel("Preferred locations", { exact: true });
    await locations.fill("QA City, QA Town");
    await locations.press("Enter");
    for (const city of ["QA City", "QA Town"]) {
      await page.getByRole("button", { name: `Remove ${city} from Preferred locations` }).click();
    }
    const stipendInput = page.getByLabel("Minimum stipend (INR / month)");
    await page.getByLabel("On-site",{exact:true}).uncheck();
    await page.getByLabel("Hybrid",{exact:true}).uncheck();
    await stipendInput.fill("25000");
    await page.getByRole("button", { name: "Save preferences" }).click();
    await expect(page.getByText("Preferences saved.")).toBeVisible();
    await page.reload();
    await page.getByRole("link", { name: "Settings" }).click();
    await page.getByRole("button", { name: "Discovery" }).click();
    await expect(page.getByLabel("Minimum stipend (INR / month)")).toHaveValue("25000");
    await expect(page.getByLabel("On-site",{exact:true})).not.toBeChecked();
    await expect(page.getByLabel("Remote / online",{exact:true})).toBeChecked();
    await page.getByLabel("On-site",{exact:true}).check();
    await page.getByLabel("Hybrid",{exact:true}).check();
    await page.getByRole("button", { name: "Roles and skills" }).click();
    await expect(page.getByRole("button",{name:"Quant only"})).toHaveAttribute("aria-pressed","true");
    await page.getByRole("button",{name:"CS only",exact:true}).click();
    await page.getByRole("button", {name:"Save preferences"}).click();
    await expect(page.getByText("Preferences saved.")).toBeVisible();

    // Keyboard navigation on Discover
    await page.getByRole("link", { name: "Discover" }).click();
    await page.getByRole("button", { name: /Sources \(/ }).click();
    await expect(page.getByRole("heading", { name: "Source health" })).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(page.getByRole("heading", { name: "Source health" })).toBeHidden();

    // The wrapped toolbar must keep the entire popover clear of the sidebar.
    await page.setViewportSize({ width: 1024, height: 768 });
    const filters = page.getByRole("button", { name: /More filters/ });
    await filters.click();
    const dialog = page.getByRole("dialog", { name: "More filters" });
    await expect(dialog).toBeInViewport({ ratio: 0.99 });
    await filters.click();

    // Mobile viewport check (no horizontal overflow)
    await page.setViewportSize({ width: 390, height: 844 });
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth > document.documentElement.clientWidth,
    );
    expect(overflow).toBeFalsy();

    // Sign out from mobile navigation drawer and verify blocked access
    await page.getByRole("button", { name: "Open navigation menu" }).click();
    await page.getByRole("button", { name: "Sign out" }).click();
    await expect(page.getByRole("heading", { name: "Sign in to TiroKors" })).toBeVisible();
    const afterLogout = await page.request.get("/api/v1/opportunities");
    expect(afterLogout.status()).toBe(401);
  });

  test("filter a multi-role internship by family, exact role and mode", async ({page}) => {
    await signInWithPassword(page, OWNER_TOKEN);
    await expect(page.getByRole("heading",{name:"Discover"})).toBeVisible();
    const title = "Synthetic IoT Firmware Intern";
    const added = await page.request.post("/api/v1/opportunities/import", {
      headers: {"X-TiroKors":"1"}, data: {title, company:"Synthetic lab", location:"Pune, India", work_mode:"remote"}
    });
    expect(added.ok()).toBeTruthy();
    const role = page.getByLabel("Role category",{exact:true});
    const mode = page.getByLabel("Work mode",{exact:true});
    const job = page.getByRole("option",{name:new RegExp(title)});
    await role.selectOption("group:CS only");
    await expect(job).toBeVisible();
    await role.selectOption("IoT");
    await expect(job).toBeVisible();
    await mode.selectOption("onsite");
    await expect(job).toHaveCount(0);
    await mode.selectOption("remote");
    await expect(job).toBeVisible();
    await role.selectOption("DevOps");
    await expect(job).toHaveCount(0);
    await role.selectOption("group:Systems & Emerging Tech");
    await expect(job).toBeVisible();
  });

  test("live discovery checks verified boards and the experimental AICTE catalogue", async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 800 });
    await signInWithPassword(page, OWNER_TOKEN);
    await expect(page.getByRole("heading", { name: "Discover" })).toBeVisible();

    test.setTimeout(310_000);
    const reset = await page.request.patch("/api/v1/preferences", {
      headers: {"X-TiroKors":"1"}, data:{stipend_min_inr:0, work_modes:["remote"], aicte_skills:"Python,Artificial Intelligence,Machine Learning,Data Science,Javascript,Deep Learning,Generative AI,Html,Web Development,Computer Vision,AI,CSS,Pytorch,Neural Networks,Tensorflow,Java,Natural Language Processing,Node.Js,React.Js,Large Language Models,AI Engineering,Full Stack Development,Llm".split(",")}
    });
    expect(reset.ok()).toBeTruthy();
    expect((await reset.json()).stipend_min_inr).toBe(0);
    await expect(page.getByRole("button", { name: "Full sync" })).toHaveCount(0);
    const runBtn = page.getByRole("button", { name: "Run discovery", exact: true }).first();
    const started = page.waitForResponse(res => res.url().endsWith("/discovery/runs") && res.request().method() === "POST");
    await runBtn.click();
    expect((await started).status()).toBe(202);
    await expect(runBtn).toBeEnabled({ timeout: 285_000 });

    // Read honest source health & run summary via authenticated session
    const sourcesRes = await page.request.get("/api/v1/sources");
    expect(sourcesRes.ok()).toBeTruthy();
    const sourcesJson = await sourcesRes.json();
    const summary = sourcesJson.last_run;
    console.log("LIVE_DISCOVERY_SUMMARY:", JSON.stringify(summary));

    const inbox = await (await page.request.get("/api/v1/opportunities")).json();
    for (const row of inbox.items) {
      if(row.source_provider !== "manual") console.log("PUBLIC_BOARD_MATCH",JSON.stringify([row.title,row.company,row.location,row.role_category,row.external_id]).slice(0,300));
    }
    const enabledAtsSources = (sourcesJson.items || []).filter(
      (s: { enabled: boolean; provider: string }) => s.enabled && s.provider !== "manual",
    );
    for (const src of enabledAtsSources) {
      if (src.provider === "aicte") {
        expect(src.external_key).toBe("aicte-internship");
        expect(src.policy_status).toBe("unverified");
        expect(src.listings_count).toBeLessThanOrEqual((summary.aicte_pages ?? 0) * 50);
      } else {
        expect(src.policy_status).toBe("verified");
      }
    }
    expect(summary).toBeTruthy();
    expect(enabledAtsSources.length).toBeGreaterThan(0);
    expect(summary.sources_checked).toBe(enabledAtsSources.length);
    expect(summary.sources_failed + summary.sources_succeeded).toBe(summary.sources_checked);
  });
});
