# 05 — AI Providers & Local Fallback

TiroKors defaults to **local-first** (`ai_provider = "ollama"`) so personal resume data is not sent to external cloud APIs unless you explicitly configure and select a cloud provider.

## Supported Providers
Configure API keys in your local `.env` file (never commit `.env`):
- **Ollama (Local Default):** Install Ollama on Windows, pull a model (e.g., `ollama pull llama3.1`), and keep `ai_provider` set to `ollama` in **Settings**. The Docker `worker` reaches your host Ollama via `host.docker.internal` (already configured in `compose.yaml`).
- **Google Gemini:** Set `GEMINI_API_KEY=...` in `.env`, restart `docker compose up -d`, and select `gemini` in **Settings**. Enter a model your account can access. For example, `gemini-3.5-flash-lite` worked in the TK-18 check. The placeholder does not save a model. Save your selection and verify that a comparison shows suggested priorities.
- **Groq:** Set `GROQ_API_KEY=...` in `.env`, restart, and select `groq` in **Settings**.
- **OpenAI:** Set `OPENAI_API_KEY=...` in `.env`, restart, and select `openai` in **Settings**.

## Local Deterministic Fallback
If you run **Compare** with AI disabled (or if no cloud key is configured), TiroKors runs a deterministic local skill-gap and ATS keyword heuristic without calling any external AI service.

Enter a model name supported by your selected provider. Settings displays whether the worker sees a cloud key. It does not validate the key. A missing model or missing cloud key keeps scoring local. AI ranking is opt-in for each comparison and sends recognized skill names. Malformed responses and timeouts leave the local result available. Matching can run without Cairo. PDF export requires Cairo, provided by the Docker image.
