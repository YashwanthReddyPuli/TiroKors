# 05 — AI Providers & Local Fallback

TiroKors defaults to **local-first** (`ai_provider = "ollama"`) so personal resume data is not sent to external cloud APIs unless you explicitly configure and select a cloud provider.

## Supported Providers
Configure API keys in your local `.env` file (never commit `.env`):
- **Ollama (Local Default):** Install Ollama on Windows, pull a model (e.g., `ollama pull llama3.1`), and keep `ai_provider` set to `ollama` in **Settings**. The Docker `worker` reaches your host Ollama via `host.docker.internal` (already configured in `compose.yaml`).
- **Google Gemini:** Set `GEMINI_API_KEY=...` in `.env`, restart `docker compose up -d`, and select `gemini` in **Settings**.
- **Groq:** Set `GROQ_API_KEY=...` in `.env`, restart, and select `groq` in **Settings**.
- **OpenAI:** Set `OPENAI_API_KEY=...` in `.env`, restart, and select `openai` in **Settings**.

## Local Deterministic Fallback
If you run **Compare** with AI disabled (or if no cloud key is configured), TiroKors runs a deterministic local skill-gap and ATS keyword heuristic without calling any external AI service.
