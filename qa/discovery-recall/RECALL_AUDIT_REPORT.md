# TK-15 — Discovery Recall Audit Report

**Base Commit:** `d25aca022f72a8e80b8458d5fb052921015f1d4d` (`feat/discovery-review`)  
**Audit Date:** `2026-12-27`

## 1. Live Read-Only Pass Summary (71 Enabled Verified Boards)
- **`targets_checked`:** `71`
- **`kept_eligible`:** `4` (pre-dedupe `4`, post-dedupe `4`, `duplicates_collapsed: 0`)
- **`rejected_role_with_india_intern`:** `29`
- **`rejected_internship_type_with_india_loc`:** `27`
- **`rejected_location_needs_review_intern`:** `59`
- **`other:ineligible`:** `7,703` | **`other:needs_review`:** `2,072`

## 2. Confirmed Errors vs. Unclear / Legitimate Rejections

### Same-Title Multi-ID Verification & Confirmed Issues
1. **[Verified Safe — Same-Board Distinct IDs Preserved]**  
   On `greenhouse/rubrik`, two distinct posting IDs (`8345283` and `8506024`) share `("Rubrik", "Product Management Intern", "Bangalore")` with distinct `apply_url`s. Both live deduplication (`4` pre-dedupe -> `4` post-dedupe, `0` collapsed) and the synthetic regression test confirm `deduplicate_opportunities` preserves both distinct requisitions.
2. **[P2 — Non-India `needs_review` Leakage]**  
   Internships in `Doha, Qatar` (`scaleai/4730834005`), `Honolulu, HI` (`palantir/a49d4181...`), `Denver, CO` (`palantir/373eb939...`), `Seoul, South Korea` (`palantir/2ad0ab10...`), `Bucharest` (`stripe/8130807`), `Dublin` (`stripe/8097801`, `mongodb/8267099`), and `In-Office` (`cloudflare/8274790`) land in `needs_review` because `_NON_INDIA_RE` / `_US_STATE_CODE_RE` lack `CO`, `HI`, `PT`, `Dublin`, `Bucharest`, `Seoul`, `Doha`.

### Legitimate Rejections (Verified Not False Negatives)
- **Role rejections (`29`):** Non-CS/AI/Product/Quant roles such as `Talent Acquisition Intern` (`paytm/6d7551f7...`), `HR Intern` (`towerresearchcapital/8239067`), `Social Media Intern` (`Swiggy/6000000001576673`), `SDR Intern`, `Intern - Legal` (`paytmpayments/fe112581...`), `Intern - Business Growth(Broking)` (`paytm/e3c540e6...`).
- **Internship-type rejections (`27`):** Full-time/senior/commercial postings with `"Internal"`, `"2026"`, or `"Trainee"` in title such as `CA Industrial Trainee` (`gleanwork/4766971005`), `Engineering Manager - Internal Systems` (`stripe/8352150`), `Assistant Manager - Business Finance | CA pass -out 2026` (`meesho/22c4a7a0...`), `Connect with us at ICLR 2026!` (`imc/4845173101`).

## 3. Prioritized Recommendations
1. **[P2]** Expand `_NON_INDIA_RE` / `_US_STATE_CODE_RE` in `backend/app/discovery/screen.py` to cover `CO`, `HI`, `PT`, `Dublin`, `Bucharest`, `Seoul`, `Doha` so `needs_review` stays focused on genuinely ambiguous remote/India-unknown listings.
2. **[P3]** Keep `test_same_title_different_posting_ids_same_board_behavior` in CI so future deduplication changes do not regress distinct team requisitions on the same board.
