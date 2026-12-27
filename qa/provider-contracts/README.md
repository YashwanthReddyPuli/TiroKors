# TK-16: Offline AI Matching & Provider Contract QA

Isolated offline verification suite for `app.matching` covering Gemini, Groq, OpenAI, and Ollama using mocked `httpx.post` calls and synthetic fixtures only.

## Running

From `qa/provider-contracts/`:

```powershell
..\..\backend\.venv\Scripts\python.exe -m pytest -v
..\..\backend\.venv\Scripts\python.exe -m ruff check .
```

Or from `backend/`:

```powershell
.venv\Scripts\python.exe -m pytest -v ..\qa\provider-contracts
.venv\Scripts\python.exe -m ruff check ..\qa\provider-contracts
```

## Notes

- Zero network calls are made; `httpx.post` is monkeypatched in every provider test.
- No real secrets, personal resumes, or raw job descriptions are used.
- `conftest.py` stubs `cairocffi` only if it is absent in the local environment so `app.matching` can be imported without native Cairo when running offline on Windows.
