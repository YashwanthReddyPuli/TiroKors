/** Typed contracts for standalone TK-10 workspace components. */

export type WorkspaceDataState = "ready" | "loading" | "empty" | "unavailable" | "error";

export interface TailoredClaimItem {
  text: string;
  evidenceIds: string[];
}

export interface ATSHeuristicSummary {
  scoreEstimate: number;
  keywordCoverage: number;
  matchedKeywords: string[];
  missingKeywords: string[];
  readabilityFlags: string[];
  riskFlags: string[];
}

export interface ResumeVersionItem {
  versionId: string;
  parentVersionId?: string | null;
  label: string;
  filename?: string | null;
  fileFormat?: "pdf" | "docx" | "txt" | null;
  contentSha256: string;
  createdAt: string;
  isScannedOrUnreadable?: boolean;
  extractionWarnings?: string[];
  skills: string[];
  renderedText: string;
  tailoredClaims?: TailoredClaimItem[];
  atsReport?: ATSHeuristicSummary | null;
}

export interface ResumeDiffView {
  baseVersionId: string;
  targetVersionId: string;
  unifiedDiff: string;
  addedLines: string[];
  removedLines: string[];
}

export type ApplicationStatus =
  | "saved"
  | "prepared"
  | "failed"
  | "needs_review"
  | "approved"
  | "applied"
  | "interview"
  | "offer"
  | "rejected"
  | "withdrawn";

export type SubmissionOutcome = "applied" | "needs_review" | "failed";

export interface ApplicationDraftPayload {
  payloadHash: string;
  tailoredHighlights: TailoredClaimItem[];
  coverLetterSubject?: string | null;
  coverLetterBody?: string | null;
  recruiterEmailSubject?: string | null;
  recruiterEmailBody?: string | null;
  evidenceIds: string[];
}

export interface ApplicationApprovalState {
  approved: boolean;
  approvedAt?: string | null;
  approvedPayloadHash?: string | null;
}

export interface ApplicationSubmissionState {
  confirmed: boolean;
  outcome?: SubmissionOutcome | null;
  confirmedAt?: string | null;
  notes?: string | null;
}

export interface ApplicationRecord {
  id: string;
  opportunityId: string;
  title: string;
  company: string;
  location?: string | null;
  workMode?: "remote" | "hybrid" | "onsite" | "unknown" | null;
  stipendMin?: number | null;
  stipendMax?: number | null;
  currency?: string | null;
  stipendPeriod?: string | null;
  status: ApplicationStatus;
  applyUrl?: string | null;
  destinationChannel: "official_portal" | "email_draft" | "manual";
  selectedResumeVersionId?: string | null;
  selectedResumeLabel?: string | null;
  selectedResumeSha256?: string | null;
  draftPayload?: ApplicationDraftPayload | null;
  riskFlags?: string[];
  approvalState: ApplicationApprovalState;
  submissionState: ApplicationSubmissionState;
  interviewAt?: string | null;
  followUpDueAt?: string | null;
  followUpNote?: string | null;
  updatedAt: string;
}
