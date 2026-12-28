import { expect, test } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { signInWithPassword } from "./authHelper";

test("synthetic resume, approval and uncertain manual outcome", async ({page}) => {
  const project = process.env.QA_COMPOSE_PROJECT;
  const env = process.env.QA_ENV_FILE;
  test.skip(!project || !env, "Requires disposable Compose fixtures");
  const pdf = execFileSync("docker", ["compose","-p",project!,"--env-file",env!,
    "exec","-T","backend","python","-c",
    "import sys; from app.documents import StructuredResume, render_pdf_bytes; sys.stdout.buffer.write(render_pdf_bytes(StructuredResume(candidate_name='Synthetic Candidate',projects=['Synthetic training project using Python'],source_sha256='synthetic')))"]);
  await signInWithPassword(page, process.env.QA_OWNER_TOKEN!);
  await page.getByRole("link",{name:"Resumes"}).click();
  await page.getByLabel("Choose resume").setInputFiles({name:"QA.pdf",mimeType:"application/pdf",buffer:pdf});
  await page.getByRole("button",{name:"Add resume"}).click();
  await expect(page.getByRole("region", { name: "Resume library" }).getByText("QA.pdf", { exact: true })).toBeVisible();
  const listing=await page.request.post("/api/v1/opportunities/import",{
    headers:{"X-TiroKors":"1"}, data:{title:"Synthetic Python Internship",company:"QA Test",location:"Pune, India",
      apply_url:"https://example.invalid/apply",description:"Python and SQL. Pay a registration fee."}});
  expect(listing.ok()).toBeTruthy();
  await page.getByRole("link",{name:"Discover"}).click();
  await page.getByRole("option",{name:/Synthetic Python Internship/}).click();
  await expect(page.getByText(/50% match · ATS/)).toBeVisible();
  await page.reload();
  await page.getByRole("option",{name:/Synthetic Python Internship/}).click();
  await expect(page.getByText(/50% match · ATS/)).toBeVisible();
  await expect(page.getByLabel("Listing warnings")).toContainText("Do not pay");

  // Use 5-step Prepare workflow modal
  await page.getByRole("button", { name: "Prepare application" }).click();
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByRole("button", { name: "Continue" }).click();
  const downloadEvent = page.waitForEvent("download");
  await page.getByRole("button",{name:"Use PDF and cover letter in draft"}).click();
  const file = await downloadEvent;
  expect(file.suggestedFilename()).toMatch(/\.pdf$/);
  await page.getByRole("button", { name: "Continue" }).click();
  await expect(page.getByLabel("Cover letter (optional)")).toHaveValue(/QA Test/);
  await page.getByRole("button",{name:"Save for review"}).click();
  const approve = page.getByRole("button",{name:"Approve exact payload"});
  await expect(approve).toBeDisabled();
  await page.getByRole("checkbox",{name:/I have reviewed/}).check();
  await approve.click();
  await page.getByRole("button", { name: "Done" }).click();

  // Tailored PDF was registered in Resumes; compare all versions locally in Discover
  // Returning from the modal should automatically load both persisted scores.
  await expect(page.getByLabel("Local resume comparison").getByRole("button")).toHaveCount(2);

  await page.getByRole("link", { name: "Applications" }).click();
  await expect(page.getByLabel("Listing warnings")).toContainText("Do not pay");
  await page.getByRole("button",{name:"Record outcome"}).click();
  await expect(page.getByRole("alert").filter({hasText:"Check the portal"})).toBeVisible();
  await page.reload();
  await page.getByRole("row", { name: /Synthetic Python Internship/ }).click();
  await expect(page.getByRole("alert").filter({hasText:"Check the portal"})).toBeVisible();
  await expect(page.getByRole("button",{name:"Approve exact payload"})).toHaveCount(0);
});
