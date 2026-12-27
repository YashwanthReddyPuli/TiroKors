import { expect, test } from "@playwright/test";
import { execFileSync } from "node:child_process";

test("synthetic resume, approval and uncertain manual outcome", async ({page}) => {
  const project = process.env.QA_COMPOSE_PROJECT;
  const env = process.env.QA_ENV_FILE;
  test.skip(!project || !env, "Requires disposable Compose fixtures");
  const pdf = execFileSync("docker", ["compose","-p",project!,"--env-file",env!,
    "exec","-T","backend","python","-c",
    "import sys; from app.documents import StructuredResume, render_pdf_bytes; sys.stdout.buffer.write(render_pdf_bytes(StructuredResume(candidate_name='Synthetic Candidate',projects=['Synthetic training project using Python'],source_sha256='synthetic')))"]);
  await page.goto("/");
  await page.getByLabel("Owner token").fill(process.env.QA_OWNER_TOKEN!);
  await page.getByRole("button",{name:"Sign in"}).click();
  await page.getByRole("link",{name:"Resumes"}).click();
  await page.getByLabel("Choose resume").setInputFiles({name:"QA.pdf",mimeType:"application/pdf",buffer:pdf});
  await page.getByRole("button",{name:"Add resume"}).click();
  await expect(page.getByText("QA.pdf",{exact:true})).toBeVisible();
  const listing=await page.request.post("/api/v1/opportunities/import",{
    headers:{"X-TiroKors":"1"}, data:{title:"Synthetic Python Internship",company:"QA Test",location:"Pune, India",
      apply_url:"https://example.invalid/apply",description:"Python and SQL"}});
  expect(listing.ok()).toBeTruthy();
  await page.getByRole("link",{name:"Discover"}).click();
  await page.getByRole("option",{name:/Synthetic Python Internship/}).click();
  await page.getByRole("button",{name:"Compare skills"}).click();
  await expect(page.getByText(/50% skill coverage/)).toBeVisible();
  await page.getByText("Prepare application",{exact:true}).click();
  await page.locator("select[name=resume_id]").selectOption({index:1});
  await page.getByRole("button",{name:"Save for review"}).click();
  const approve=page.getByRole("button",{name:"Approve exact payload"});
  await expect(approve).toBeDisabled();
  await page.getByRole("checkbox",{name:/I have reviewed/}).check();
  await approve.click();
  await page.getByRole("button",{name:"Record outcome"}).click();
  await expect(page.getByRole("alert").filter({hasText:"Check the portal"})).toBeVisible();
  await page.reload();
  await expect(page.getByRole("alert").filter({hasText:"Check the portal"})).toBeVisible();
  await expect(approve).toHaveCount(0);
});
