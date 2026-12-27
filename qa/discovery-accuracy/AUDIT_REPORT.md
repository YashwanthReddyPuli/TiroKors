# Discovery Accuracy & India Eligibility Audit Report

**Branch:** `qa/discovery-accuracy` (based on `origin/test/discovery` `9f2dcb9`)  
**Diagnostic Command:**
```powershell
python qa/discovery-accuracy/diagnose.py --live
```

## 1. Root Cause Analysis: Why India-Eligible Count Was Zero
1. **Source Coverage Mismatch (Primary Cause):** All 10 enabled `verified` boards in `backend/app/discovery/registry.py` (`databricks`, `scaleai`, `anthropic`, `palantir`, `perplexity`, `cohere`, `modal`, `langfuse`, `elevenlabs`, `linear`) are US/EU-headquartered companies whose live internship openings during the audit window were all in US/EU locations (`132 ineligible`, `73 needs_review` for European/US cities such as Belgrade, Aarhus, Washington DC, Detroit MI). Meanwhile, all India-focused employers in `registry.py` (`sarvam`, `razorpay`, `groww`, `browserstack`, `postman`, `cred`, `meesho`, `swiggy`, `zetwerk`) are marked `unverified` (`enabled=False`).
2. **Strict `elig_status != "eligible"` Drop in `service.py`:** `DiscoveryService.run_discovery` drops `needs_review` items (`73` in live run) rather than routing ambiguous remote/unrecognized locations to review.
3. **False-Positive Internship Classification (`is_internship_posting`):** `filters.py` matches `"internship duration"` / `"stipend"` anywhere in the description, which misclassified full-time Scale AI roles (e.g. `Account Executive, Army`, `Account Executive, Navy`) as internships (`interns=31` on `scaleai`).

## 2. Live Diagnostic Counts (10 Enabled Verified Boards)
- **Total fetched:** `2383` (`2383` normalized)
- **Filtered as non-internship:** `2178`
- **Internships retained:** `205` (`role_ok=205`)
- **Eligibility breakdown:** `0 eligible`, `132 ineligible`, `73 needs_review`

| Source | Fetched | Internships | Role Kept | India Eligible |
|---|---:|---:|---:|---:|
| `greenhouse/databricks` | 717 | 11 | 11 | 0 |
| `greenhouse/scaleai` | 150 | 31 | 31 | 0 |
| `greenhouse/anthropic` | 738 | 3 | 3 | 0 |
| `lever/palantir` | 315 | 46 | 46 | 0 |
| `ashby/perplexity` | 153 | 3 | 3 | 0 |
| `ashby/cohere` | 141 | 41 | 41 | 0 |
| `ashby/modal` | 73 | 1 | 1 | 0 |
| `ashby/langfuse` | 0 | 0 | 0 | 0 |
| `ashby/elevenlabs` | 66 | 54 | 54 | 0 |
| `ashby/linear` | 30 | 15 | 15 | 0 |

## 3. Confirmed False Negatives & Classification Gaps (Synthetic Regression Suite)
1. **Standalone `IN` / `IND` country codes (`india_in_code_only`):** `eligibility.py` `_INDIA_LOCATION_RE` matches `india` and Indian cities, but does not match standalone `\bIN\b` or `\bIND\b` when no city name is present.
2. **`AI/ML` slash title variant (`ai_ml_slash_variant`):** `filters.py` `DEFAULT_ROLE_CATEGORIES` lacks `"ai/ml"` as a keyword, causing `"AI/ML Intern"` with minimal description text to be dropped.
3. **`Management Trainee` false positive (`management_trainee_non_intern`):** `filters.py` `_INTERN_TITLE_RE` matches `\btrainee\b` unconditionally, classifying full-time sales/management trainee programs as internships.
4. **Non-India city/state false `needs_review`:** Cities like `Belgrade, Serbia`, `Aarhus, Denmark`, and `Detroit, MI; Huntsville, AL` fall through to `needs_review` because `_NON_INDIA_LOCATION_RE` lacks US state codes and additional European countries.

## 4. Recommended Fixes (for Codex / TK-03)
1. Verify and enable genuine India-hiring ATS boards in `registry.py` (discovering valid Greenhouse/Lever/Ashby tokens for Indian AI/tech companies).
2. Add case-sensitive `\bIND\b` / `, IN\b` matching in `eligibility.py` without loosening ambiguous `Remote` or missing-location rules.
3. Add `"ai/ml"` to `DEFAULT_ROLE_CATEGORIES` in `filters.py` and tighten `is_internship_posting` so full-time `Account Executive` / `Management Trainee` roles are not misclassified from boilerplate footer text.
