# TK-16: Offline AI Matching & Provider Contract QA Report

**Base Commit:** `c35bd002d61fb651d06b85611fd1b9c03e9baa59` (`feat/discovery-review`)  
**Suite:** `qa/provider-contracts/test_provider_contracts.py`

## 1. Scope & Coverage

All tests run 100% offline using `monkeypatch` on `httpx.post` and synthetic inputs across all four configured providers (`gemini`, `groq`, `openai`, `ollama`):

- **Request shape & auth:** Exact endpoint URLs (`app.matching.ENDPOINTS`), `timeout=15`, `follow_redirects=False`, `trust_env=False`, `Authorization: Bearer <key>` for `gemini`/`groq`/`openai`, empty headers (`{}`) for `ollama`, and `system` + `user` message JSON schema.
- **Missing configuration:** Missing `<PROVIDER>_API_KEY` for keyed providers and blank/whitespace `model` for all 4 providers return `ai="unconfigured"` with `priority=[]` without calling `httpx.post`. `missing=[]` returns `ai="unnecessary"` and `provider=None` returns `ai="off"` without HTTP calls.
- **Invalid JSON & schema violations:** Non-JSON HTTP 200 body, missing/empty `choices`, prose or markdown-fenced JSON `content`, extra keys (`extra="forbid"`), empty `skills` (`min_length=1`), and >3 `skills` (`max_length=3`) all fall back cleanly (`ai="fallback"`, `priority=[]`) while preserving deterministic local `score`, `ats`, `matched`, and `missing`.
- **Unknown or repeated skills:** Repeated skills (`["SQL", "SQL"]`), invented/unknown skills mixed with valid ones (`["SQL", "Kubernetes"]`), and case mismatches (`["sql"]`) are rejected to `ai="fallback"`.
- **Rate limits, server errors, and timeouts:** `429`, `503`, `httpx.ReadTimeout`, and `httpx.ConnectTimeout` across all 4 providers fall back cleanly to deterministic local scoring.
- **Privacy & boundary enforcement (`match_resume`):** Synthetic resume text, contact details, raw job description text, prompt-injection strings, and API keys never appear in outbound prompts or `DEBUG`-level Python logs.

## 2. Reproducible Bugs & Packaging Observations

1. **[Bug — Unhandled `AttributeError` when `model=None`]**  
   In `backend/app/matching.py:32` (`priorities`), `if not model.strip() ...` raises `AttributeError: 'NoneType' object has no attribute 'strip'` if `model` is `None` when a `provider` is supplied (not caught by `except (httpx.HTTPError, ValueError, TypeError, KeyError, IndexError)`).  
   - **Repro:** `app.matching.priorities("openai", None, ["Python"], ["SQL"])` (verified in `test_reproducible_bug_none_model_raises_attribute_error`).  
   - **Recommendation:** Guard `not (model or "").strip()` in `priorities()`.
2. **[Packaging Observation — Transitive `cairocffi` import on `app.matching`]**  
   `backend/app/matching.py:12` imports `compute_ats_heuristics` from `app.documents.tailoring`, which triggers `app/documents/__init__.py` -> `generator.py` -> `pdf.py` -> top-level `import cairocffi`. On Windows environments without native Cairo / `cairocffi` installed, importing `app.matching` fails with `ModuleNotFoundError: No module named 'cairocffi'` even though matching does not render PDFs.  
   - **Workaround in QA suite:** `qa/provider-contracts/conftest.py` stubs `cairocffi` only if missing locally.
