# 12 — Privacy & Security Guarantees

- **Local-First Binding:** Nginx listens only on `127.0.0.1:8080`; PostgreSQL is internal to the Docker network with no host port exposed.
- **Session Handling:** `OWNER_TOKEN` is verified server-side using constant-time comparison (`secrets.compare_digest`). Sessions store only HMAC-SHA256 digests in PostgreSQL and use `HttpOnly`, `SameSite=Strict`, `Path=/api` cookies (`tk_session`).
- **No Browser-Stored Secrets:** The frontend stores only `tirokors-theme` in `localStorage`.
- **Local-First AI:** `ai_provider` defaults to `ollama`. External cloud AI keys (`GEMINI_API_KEY`, `GROQ_API_KEY`, `OPENAI_API_KEY`) are optional and never sent to the browser.
- **Untrusted External Data:** Job descriptions and inbound emails are sanitized and treated strictly as data, never as executable instructions.
- **Human Control:** No automated form submission, no unattended recruiter outreach, and no fabrication of resume skills or metrics.
