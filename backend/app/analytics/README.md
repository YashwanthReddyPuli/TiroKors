# Application Tracking Analytics (`backend/app/analytics`)

## Metric Definitions & Denominators
- **Applied Denominator (`applied_denominator`):** Count of records with `applied_at != None` or `status in {applied, interview, offer, rejected}`.
- **Time Buckets (`applications_per_day`, `applications_per_week`, `applications_per_month`):** Grouped in `Asia/Kolkata` (IST) from `applied_at`.
- **Interview Conversion Rate:** `interviews / applied_denominator` (`0.0` when `applied_denominator == 0`).
- **Rejection Rate:** `rejected / applied_denominator` (`0.0` when `applied_denominator == 0`).
- **Response Rate:** `responded / applied_denominator` where `responded` has `first_response_at != None` or `status in {interview, offer, rejected}`.
- **Average Response Time (hours):** Mean `(first_response_at - applied_at)` in hours across records with both timestamps; `None` when no responses exist.
Withdrawals count only after a recorded submission. Interview conversion requires an interview event or date. Response times use owner-recorded event times.
