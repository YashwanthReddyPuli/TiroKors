# Discovery Quality & Normalization (`backend/app/discovery/quality`)

Resolves all confirmed classification gaps documented in PR #26 without modifying shared APIs, models, or migrations:
- Standalone `IN` / `IND` country codes (case-sensitive) and Indian city/state aliases.
- `AI/ML` slash title variants and configurable `Software Engineering` category.
- Rejects non-technical `Management Trainee` and commercial `Account Executive` description-boilerplate false positives.
- Distinguishes `unpaid` (`is_unpaid=True, min=0`) from `undisclosed` (`is_unpaid=None, min=None`), preserving `original_compensation_text`.
- Conservative cross-source deduplication preserving distinct city/role openings.
- Preserves `needs_review` separately from confirmed `eligible` listings, with per-stage `FilterDecision` explainability.
