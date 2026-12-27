# TiroKors architecture
Single-owner, India-focused CS and quant internship automation. Python/FastAPI, React/TypeScript/Vite, PostgreSQL, Docker Compose. MIT. UI is an inbox-first productivity tool with Discover, Applications, Resumes and Settings, source freshness and clear empty/error states.

```mermaid
flowchart TD
 UI[React dashboard] --> API[FastAPI REST API]
 MCP[Scoped MCP client] --> API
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
 W --> R[Private resume volume]
```

## Product rules
Roles and exclusions, India location, work mode, stipend, eligibility, schedule and AI model are editable. Unknown facts require review, not false certainty. Match gate: explicit eligibility before score; weights required skills 35, projects/experience 20, preferred skills 15, role relevance 15, location 10, stipend 5; unknown facts lower confidence. ATS estimate is heuristic. Risk flags cite evidence and never guarantee safety. Multiple versioned resumes, truthful cover letter/recruiter draft, one-time approval binds exact payload; official application link is default. Only verified or manual-confirmed outcomes are submitted. Gmail correlation uncertain cases require manual review.
## Source strategy
MVP public documented job board feeds (Greenhouse, Lever, Ashby, subject to permitted use), manual imports. LinkedIn, Internshala, Naukri, Indeed, Wellfound, Unstop, Foundit, Cutshort, Hirist, AICTE and Telegram source capabilities must be individually validated. Native alerts/manual imports and authorized bot channels are alternatives; never label imports as autonomous scrape. Keep provenance, last success, failures and unsupported status. No fabricated postings.
## Deployment
Local-first, loopback port 8080, private DB, health checks and one-shot migration. Development foundation is not production-ready authentication. Do not expose to internet until owner auth, secret handling, TLS, CSRF, dependency review, backup and rate limits tested. Worker and scheduler to be added, durable PostgreSQL job leases, idempotency and retry policies. Do not publish personal data or production .env.
## Reference projects
https://github.com/Sarthzk/internship-tracker — source catalog and diffing
https://github.com/vesaias/JobNavigator — modular job automation
https://github.com/KunalScriptz/jobforgex — resume and tracking
https://github.com/DaKheera47/job-ops — email event workflow
https://github.com/speedyapply/JobSpy — connector patterns
Study docs; check licenses before any code reuse. All implementation here original.
