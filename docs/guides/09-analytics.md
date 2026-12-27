# 09 — Application Analytics

## Integrated Analytics (`GET /api/v1/analytics`)
The **Applications** tracker displays live statistics computed from your recorded application milestones:
- **Applied denominator:** Applications with a recorded submission (`applied`, `interview`, `offer`, `rejected`). Withdrawals without submission do not inflate conversion rates.
- **Rates & Timestamps:** Interview conversion rate, rejection rate, response rate, and average response time (grouped in `Asia/Kolkata` IST).
- **Breakdowns:** Source performance, role category performance, and resume version performance.

> [!NOTE]
> When fewer than 5 applications have been submitted, percentages fluctuate sharply. Treat small-sample rates cautiously.

## Standalone & Awaiting Integration (PR #32)
Extended discovery trends, match score distributions, response-time histograms, and formula-safe CSV/JSON exports are implemented in `backend/app/analytics/insights.py` and `exports.py`.
