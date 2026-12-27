# 06 — Application Approval & Tracking

TiroKors never submits applications or contacts recruiters automatically. Every submission requires explicit one-time approval and separate manual confirmation.

## Application Lifecycle
```mermaid
flowchart LR
  P["Prepared (Draft)"] --> A["Approved (Exact Payload Hash)"]
  A --> AP["Applied (Manual Confirmation)"]
  AP --> I["Interview (IST Date)"]
  I --> O["Offer / Rejected / Withdrawn"]
```

## Step-by-Step Workflow
1. **Prepare Draft:** On an internship in **Discover**, open **Prepare application**, select your **Resume**, enter an `https://` **Destination URL**, add an optional **Cover letter**, and click **Save for review**.
2. **One-Time Payload Approval:** Open **Applications**, review the selected resume version, destination URL, and draft payload, then click **Approve exact payload**.
   - *Material Edit Invalidation:* If you edit the draft, resume, or cover letter after approval, the prior approval is automatically invalidated and you must re-approve.
   - *Duplicate Approval Block:* Approving the same unchanged revision twice is rejected (`409`).
3. **Manual Submission & Confirmation:** Open the official `https://` link yourself, submit on the employer's portal, and separately record the outcome (`applied`, `needs_review`, or `failed`) in TiroKors.
4. **Interviews, Follow-ups & History:** Move applied records to `interview` to set an **Interview date (Asia/Kolkata)** and **Follow-up reminder**, and expand **Activity history** to inspect every revision and timestamp.
