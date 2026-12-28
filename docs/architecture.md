# TiroKors architecture
Single-owner, India-focused CS and quant internship automation. Python/FastAPI, React/TypeScript/Vite, PostgreSQL, Docker Compose. MIT. UI is an inbox-first productivity tool with Discover, Applications, Resumes and Settings, source freshness and clear empty/error states.

```mermaid
flowchart TD
 UI[React dashboard] --> API[FastAPI REST API]
 API --> DB[(PostgreSQL)]
 API --> Q[Durable task queue]
 Q --> W[Python worker]
 W --> C[Permitted source connectors]
 C --> N[Normalize / deduplicate / eligibility]
 N --> M[Evidence-based matching and risk flags]
 M --> DB
 W --> P[AI providers: Gemini / Groq / OpenAI / Ollama]
 W --> G[Gmail tracking]
 W --> T[Telegram / email notifications]
 API --> R[Resume extraction and rendering]
 R --> DB
```

## Local runtime

The frontend publishes only `127.0.0.1:8080`. Nginx serves static assets and proxies `/api/` to the internal FastAPI service. PostgreSQL stores task leases, extracted resume text, opportunities, preferences, password hashes, application history and encrypted Gmail authorization. Original resume binaries stay with the owner.

Compose starts PostgreSQL, runs Alembic once, then starts the API and worker. The worker records its check-in in PostgreSQL and updates a container-local health marker after commit. Health checks require a recent marker and a working dashboard proxy. The worker polls a durable queue, runs optional searches at the saved interval and checks mail, shortlists and alerts about every five minutes while idle.

## Discovery and matching

Greenhouse, Lever, Ashby and SmartRecruiters supply permitted listings. Email parsing and manual imports supplement them. Listings pass India eligibility, role screening and duplicate checks. Local scoring compares recognized skills. [Resume ranking](guides/04-resumes.md) separates related evidence from exact matches. Optional AI prioritizes gaps. Risk warnings and ATS estimates are heuristics.

## Owner boundaries

The owner confirms setup and receives a revocable session. Writes require a same-origin client header. Approval binds the reviewed packet to its revision and content hash. Edits invalidate approval. The owner submits on the employer site and records the outcome. Gmail suggestions require review. External alerts and provider calls are opt-in.

## Reference projects
https://github.com/Sarthzk/internship-tracker — source catalog and diffing
https://github.com/vesaias/JobNavigator — modular job automation
https://github.com/KunalScriptz/jobforgex — resume and tracking
https://github.com/DaKheera47/job-ops — email event workflow
https://github.com/speedyapply/JobSpy — connector patterns
Study docs; check licenses before any code reuse. All implementation here original.
