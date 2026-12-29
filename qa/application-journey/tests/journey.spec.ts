import { expect, test } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { buildSyntheticDocxBuffer, buildSyntheticPdfBuffer } from "./synthetic-fixtures";

const OWNER_TOKEN = process.env.QA_OWNER_TOKEN || "";
const COMPOSE_PROJECT = process.env.QA_COMPOSE_PROJECT || "";
const COMPOSE_ENV_FILE = process.env.QA_ENV_FILE || "";

test.describe("Full Application Journey QA (Steps 1–23)", () => {
  test.beforeEach(() => {
    if (!OWNER_TOKEN) {
      throw new Error("QA_OWNER_TOKEN must be set to a temporary random test token.");
    }
  });

  test("complete 23-step authenticated application lifecycle journey", async ({ page, request }) => {
    await page.setViewportSize({ width: 1280, height: 800 });

    // 1-2. Protected routes blocked (401) -> Owner login
    for (const ep of ["/api/v1/opportunities", "/api/v1/resumes", "/api/v1/applications", "/api/v1/analytics"]) {
      const r = await request.get(ep);
      expect(r.status()).toBe(401);
    }

    await page.goto("/");
    const setupH = page.getByRole("heading", { name: /Set up owner password|Migrate to password login/i });
    const loginH = page.getByRole("heading", { name: /Sign in to TiroKors/i });
    await setupH.or(loginH).waitFor({ timeout: 15000 });
    const qaPass = process.env.QA_TEST_PASSWORD || "test-example-passphrase-1";
    if (await setupH.isVisible()) {
      await page.locator("#bootstrap-secret").fill(OWNER_TOKEN);
      await page.locator("#setup-password").fill(qaPass);
      await page.locator("#setup-confirm").fill(qaPass);
      await page.getByRole("button", { name: /Create password/i }).click();
      await page.getByLabel("I have stored these recovery codes securely").check();
      await page.getByRole("button", { name: "Complete setup" }).click();
    } else {
      await page.locator("#login-password").fill(qaPass);
      await page.getByRole("button", { name: "Sign in" }).click();
    }
    await expect(page.getByRole("heading", { name: "Discover" })).toBeVisible();

    // 3. Settings configuration
    await page.getByRole("link", { name: "Settings" }).click();
    await page.getByRole("button", { name: "Discovery" }).click();
    await page.getByLabel("Minimum stipend (INR / month)").fill("30000");
    await page.getByRole("button", { name: "Save preferences" }).click();
    await expect(page.getByText("Preferences saved.")).toBeVisible();

    // 4-6. Synthetic internship import twice (dedupe) + Save
    await page.getByRole("link", { name: "Discover" }).click();
    const title = "QA Journey AI Intern";
    const company = "TiroKors Synthetic Corp";
    const destUrl = "https://boards.greenhouse.io/tirokors-synthetic/jobs/1";

    for (let i = 0; i < 2; i += 1) {
      await page.getByRole("button", { name: /^Import$/ }).click();
      await page.getByLabel("Role title *").fill(title);
      await page.getByLabel("Company *").fill(company);
      await page.getByLabel("Location").fill("Bengaluru, India");
      await page.getByLabel("Apply URL").fill(destUrl);
      await page.getByLabel("Description").fill("Require Python, FastAPI, SQL, and Docker.");
      const imported = page.waitForResponse((response) =>
        response.url().endsWith("/api/v1/opportunities/import") && response.request().method() === "POST",
        { timeout: 15000 },
      );
      await page.getByRole("button", { name: "Import listing" }).click();
      const response = await imported;
      expect(response.ok(), `Import ${i + 1} returned HTTP ${response.status()}`).toBe(true);
      await expect(page.getByRole("heading", { name: "Import opportunity" })).toBeHidden();
    }
    await expect(page.getByRole("option", { name: new RegExp(title) })).toHaveCount(1);
    await page.getByRole("option", {name:new RegExp(title)}).click();
    await page.getByRole("region", { name: "Opportunity details" }).getByRole("button", { name: /^Save$/ }).click();
    await expect(page.getByRole("region", { name: "Opportunity details" }).getByRole("button", { name: /^Saved$/ })).toBeVisible();

    // 7-8. Synthetic PDF and DOCX resume upload
    await page.getByRole("link", { name: "Resumes" }).click();
    const pdfBuf = buildSyntheticPdfBuffer(
      "Synthetic Candidate Python FastAPI SQL B.Tech AI Engineering 2027",
    );
    const docxBuf = buildSyntheticDocxBuffer(
      "Synthetic Candidate Python FastAPI PyTorch LangGraph RAG 2027",
    );

    await page.getByLabel("Choose resume").setInputFiles({
      name: "synthetic_v1.pdf",
      mimeType: "application/pdf",
      buffer: pdfBuf,
    });
    await page.getByRole("button", { name: "Add resume" }).click();
    await expect(page.getByRole("region", { name: "Resume library" }).getByText("synthetic_v1.pdf")).toBeVisible();

    await page.getByLabel("Choose resume").setInputFiles({
      name: "synthetic_v2.docx",
      mimeType: "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
      buffer: docxBuf,
    });
    await page.getByRole("button", { name: "Add resume" }).click();
    await expect(page.getByRole("region", { name: "Resume library" }).getByText("synthetic_v2.docx")).toBeVisible();

    // 9-11. Resume selection, local matching + ATS heuristic + skill gap
    await page.getByRole("link", { name: "Discover" }).click();
    await page.getByRole("option", { name: new RegExp(title) }).click();
    const compareBtn = page.getByRole("button", { name: "Compare skills", exact: true });
    await compareBtn.click();
    await expect(page.getByText(/match.*ATS/)).toBeVisible();

    // 12-13. Draft creation + missing/invalid info check (non-HTTPS destination rejected via API)
    const oppsRes = await page.request.get("/api/v1/opportunities");
    const oppsJson = await oppsRes.json();
    const oppId = oppsJson.items.find((item:{title:string})=>item.title===title).id as string;
    const resumesRes = await page.request.get("/api/v1/resumes");
    const resumesJson = await resumesRes.json();
    const resumeId = resumesJson[0].id as string;

    const badDraft = await page.request.post("/api/v1/applications", {
      headers: {"X-TiroKors":"1"},
      data: {
        opportunity_id: oppId,
        resume_id: resumeId,
        destination: "http://insecure.example.com/apply",
        cover_letter: "",
      },
    });
    expect(badDraft.status()).toBe(422);

    // Valid draft creation through 5-step Prepare UI
    await page.getByRole("button", { name: "Prepare application" }).click();
    await page.getByRole("button", { name: "Continue" }).click();
    await page.getByRole("button", { name: "Continue" }).click();
    await page.getByRole("button", { name: "Continue" }).click();
    await page.getByLabel("Destination URL").fill(destUrl);
    await page.getByLabel("Cover letter (optional)").fill("Grounded synthetic cover letter v1.");
    await page.getByRole("button", { name: "Save for review" }).click();
    await page.getByRole("button", { name: "Done" }).click();
    await page.getByRole("link", { name: "Applications" }).click();

    await expect(page.locator("#page-title")).toHaveText("Applications");

    // 14. Approval + 16. Duplicate approval prevention (409)
    const appsRes1 = await page.request.get("/api/v1/applications");
    const apps1 = await appsRes1.json();
    const appId = apps1[0].id as string;
    const rev1 = apps1[0].revision as number;
    const hash1 = apps1[0].draftPayload.payloadHash as string;

    const approve1 = await page.request.post(`/api/v1/applications/${appId}/approve`, {
      headers: {"X-TiroKors":"1"},
      data: { revision: rev1, payload_hash: hash1 },
    });
    expect(approve1.status()).toBe(200);

    const dupApprove = await page.request.post(`/api/v1/applications/${appId}/approve`, {
      headers: {"X-TiroKors":"1"},
      data: { revision: rev1 + 1, payload_hash: hash1 },
    });
    expect(dupApprove.status()).toBe(409);

    // 15. Material edit invalidates approval
    const edited = await page.request.post("/api/v1/applications", {
      headers: {"X-TiroKors":"1"},
      data: {
        opportunity_id: oppId,
        resume_id: resumeId,
        destination: destUrl,
        cover_letter: "Materially updated cover letter v2.",
        revision: rev1 + 1,
      },
    });
    expect(edited.status()).toBe(200);
    const editedJson = await edited.json();
    expect(editedJson.approvalState.approved).toBe(false);
    expect(editedJson.status).toBe("prepared");

    // Re-approve v2 & 17. Manual outcome recording
    const reapprove = await page.request.post(`/api/v1/applications/${appId}/approve`, {
      headers: {"X-TiroKors":"1"},
      data: { revision: editedJson.revision, payload_hash: editedJson.draftPayload.payloadHash },
    });
    expect(reapprove.status()).toBe(200);
    const reapprovedJson = await reapprove.json();

    const confirmRes = await page.request.post(`/api/v1/applications/${appId}/confirm`, {
      headers: {"X-TiroKors":"1"},
      data: {
        revision: reapprovedJson.revision,
        payload_hash: reapprovedJson.draftPayload.payloadHash,
        outcome: "applied",
        note: "Recorded synthetic confirmation",
      },
    });
    expect(confirmRes.status()).toBe(200);
    const confirmedJson = await confirmRes.json();
    expect(confirmedJson.status).toBe("applied");

    // 18-20. Status history, interview scheduling, follow-up reminder
    const moveInterview = await page.request.patch(`/api/v1/applications/${appId}`, {
      headers: {"X-TiroKors":"1"},
      data: {
        revision: confirmedJson.revision,
        status: "interview",
        interview_at: "2026-12-30T10:00:00Z",
        follow_up_at: "2027-01-02T09:00:00Z",
        note: "Technical round scheduled",
      },
    });
    expect(moveInterview.status()).toBe(200);

    const histRes = await page.request.get(`/api/v1/applications/${appId}/history`);
    expect(histRes.status()).toBe(200);
    const hist = await histRes.json();
    expect(hist.length).toBeGreaterThanOrEqual(5);

    // 21. Analytics updates
    const analyticsRes = await page.request.get("/api/v1/analytics");
    expect(analyticsRes.status()).toBe(200);
    const analytics = await analyticsRes.json();
    expect(analytics.total).toBeGreaterThanOrEqual(1);
    expect(analytics.summary.applied_denominator).toBeGreaterThanOrEqual(1);

    // 22. Persistence after API restart
    if (COMPOSE_PROJECT) {
      const args = ["compose", "-p", COMPOSE_PROJECT];
      if (COMPOSE_ENV_FILE) args.push("--env-file", COMPOSE_ENV_FILE);
      args.push("restart", "backend");
      execFileSync("docker", args, { stdio: "inherit" });
      await expect(async () => {
        const h = await page.request.get("/api/v1/health");
        expect(h.ok()).toBeTruthy();
      }).toPass({ timeout: 30_000 });
      await page.reload();
      await expect(page.getByText(title).first()).toBeVisible();
    }

    // Mobile & keyboard checks
    await page.setViewportSize({ width: 390, height: 844 });
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth > document.documentElement.clientWidth,
    );
    expect(overflow).toBeFalsy();

    // 23. Logout via mobile drawer and blocked access
    await page.getByRole("button", { name: "Open navigation menu" }).click();
    await page.getByRole("button", { name: "Sign out" }).click();
    await expect(page.getByRole("heading", { name: "Sign in to TiroKors" })).toBeVisible();
    const afterLogout = await page.request.get("/api/v1/applications");
    expect(afterLogout.status()).toBe(401);
  });
});
