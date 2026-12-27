# Analytics Consolidation & Insights (`backend/app/analytics/insights.py` & `exports.py`)

## Compatibility & Migration Recommendation (PR #24 vs PR #25)
- **PR #25 (`feat/applications`) supersedes PR #24 (`feat/application-analytics`)** and already integrates `backend/app/analytics/` with `needs_review` and `failed` statuses plus stricter withdrawal/interview rules.
- **Recommendation:** Close PR #24 in favor of PR #25, and merge this additive PR (`feat/analytics-insights`) on top of `feat/applications` (PR #25) so there is a single canonical analytics package.

## Added Modules
- `insights.py`: `compute_discovery_insights`, `compute_extended_insights` (date/source/role filters, `application_id` deduplication, assessment conversion with `None` for zero denominator, response time buckets, overdue vs upcoming follow-ups, IST activity calendar, and `low_sample_warning` when `< 5` samples).
- `exports.py`: `sanitize_csv_cell`, `export_applications_csv`, `export_report_json` (prevents Excel/Sheets formula injection by prefixing leading `=`, `+`, `-`, `@`, `\t`, `\r` with `'`).
