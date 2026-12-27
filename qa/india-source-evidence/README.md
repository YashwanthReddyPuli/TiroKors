# TK-14 — Additional Verified India Internship Sources

Read-only verification of **21 new India-hiring employers** across Greenhouse and Ashby (quant, SaaS, AI, and product), strictly excluding all existing boards and duplicate employers in `backend/app/discovery/registry.py` and `india_expansion/manifest.py`.

## Reproducible Command
```powershell
cd qa/india-source-evidence
python verify_sources.py
```

## Methodology & Limits
- Uses only documented public JSON endpoints (`boards-api.greenhouse.io`, `api.ashbyhq.com`) with `content=false` on Greenhouse, `0.25s` spacing between requests, and `12s` timeout.
- Never stores job descriptions, credentials, or personal data in `evidence.json`.
- **Snapshot Finding (`2026-12-27`):** All 21 new boards returned HTTP 200 with active India openings, and `0` currently open India CS/product/quant internships in this December snapshot (zero matches is valid and reported honestly).
