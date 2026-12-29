# TiroKors

[![CI](https://github.com/YashwanthReddyPuli/TiroKors/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/YashwanthReddyPuli/TiroKors/actions/workflows/ci.yml)
[![License MIT](https://img.shields.io/badge/license-MIT-245ce3)](LICENSE)
![Docker Compose](https://img.shields.io/badge/Docker-Compose-1769aa)

A single-owner dashboard for finding computer science and quant internships in India. Search employer feeds, compare your resumes, prepare a tailored application and track interviews from one local workspace.

**[v1.0.0](https://github.com/YashwanthReddyPuli/TiroKors/releases/tag/v1.0.0)** · **[Changelog](CHANGELOG.md)** · [Windows setup](WINDOWS.md) · [Feature status](docs/guides/14-feature-status.md) · [Backup and restore](docs/guides/10-backup-restore.md) · [MIT license](LICENSE)

![Discover with a selected machine learning internship and resume comparison](docs/images/discover.png)

*The running dashboard with fictional companies, jobs and resume data.*

<details>
<summary>View Settings in dark mode</summary>

![Theme choices in Settings](docs/images/settings.png)

</details>

Discovery includes the experimental [AICTE public catalogue](docs/AICTE-access.md) by default. Every **Run discovery** request scans matching AICTE pages within the [documented limits](docs/AICTE-access.md). Set `AICTE_PUBLIC_DISCOVERY=0` in `.env` to opt out. Background scheduling remains opt-in.


## Start on Windows

For a **new installation**, start Docker Desktop in Linux container mode. Run these commands in PowerShell from a folder where you keep private projects. Git and PowerShell 5.1 or later are required. Docker supplies the application runtimes.

```powershell
git clone --branch main https://github.com/YashwanthReddyPuli/TiroKors.git TiroKors-Local
cd TiroKors-Local
.\scripts\local.ps1
```

The helper creates a private `.env`, starts the services and opens [the dashboard](http://127.0.0.1:8080). Run `.\scripts\local.ps1 -Action CopyToken` once to copy the setup secret. Paste it into setup, choose your password, save the eight recovery codes privately and clear clipboard history. Use your password on subsequent visits.

**Already using TiroKors?** Keep your existing checkout, Compose project, volume and configuration together. [Back up before updating](WINDOWS.md#update-an-existing-installation). A fresh clone starts a separate workspace.

[Manual Docker setup](docs/guides/01-installation.md) covers other environments. Only the dashboard port is published, on loopback. Keep the service private.

## Your first search

1. **Settings** — Choose roles, work modes and minimum stipend. New profiles use 62 CS categories. All 72 categories are selectable. Save your preferences.
2. **Discover** — Run discovery and open Sources to see successes and failures. Zero eligible results is possible. You can [import a listing manually](docs/guides/03-discovery.md).
3. **Resumes** — Add one or more readable PDFs or DOCX files. Open a listing and [compare resume versions](docs/guides/04-resumes.md). Scores reflect recognized skills and readability. They cannot predict acceptance.
4. **Applications** — Review the tailored documents, destination and cover letter. Approval applies to that exact draft. Submit on the employer's site yourself, then [record the outcome](docs/guides/06-applications.md). Track follow-ups, interviews and [analytics](docs/guides/09-analytics.md).

## Optional automation

The local worker runs while your computer is awake and Docker is running. Set `AUTO_DISCOVERY=1` in `.env` and rerun the startup command for scheduled searches. The default interval is two hours. Manual search works with scheduling off.

| Goal | Setup |
| --- | --- |
| Prioritize missing skills with a model | [Gemini, Groq, OpenAI or Ollama](docs/guides/05-ai-providers.md) |
| Import jobs from labeled mail and review interview suggestions | [Read-only Gmail](docs/guides/07-gmail.md) |
| Receive private shortlist alerts or digest emails | [Telegram and SMTP](docs/guides/08-notifications.md) |
| Check a configured provider or delivery channel | [Live checks](docs/guides/15-live-checks.md) |

None of these accounts are required for discovery, local matching or tracking. Keep your original resume files. PostgreSQL stores extracted text, metadata and application history. Protect backups and store the matching `.env` separately.

## Project documentation

[Documentation index](docs/README.md) · [Architecture](docs/architecture.md) · [API](docs/CONTRACTS.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md)
