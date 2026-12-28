# Contributing to TiroKors

Start with the [architecture](docs/architecture.md) and [API contracts](docs/CONTRACTS.md). Keep one behavior change per pull request. For a new job source, include evidence that automated access is permitted, rate limits, a synthetic fixture and tests for India eligibility and duplicates.

## Development checks

Use a clean checkout. Keep personal data, browser traces, credentials and private backups outside Git. Never point tests at your real installation. The database tests clear tables.

### Backend

From `backend`, use a Python 3.12 virtual environment with Cairo and DejaVu fonts installed.

```sh
python -m pip install -e '.[dev]'
ruff check .
python -m pytest -q
python ../scripts/check_guides.py
```

Database tests skip without `TIRO_TEST_DATABASE_URL`. For full coverage, create a disposable PostgreSQL 16 database, set both `DATABASE_URL` and `TIRO_TEST_DATABASE_URL` to its SQLAlchemy URL using the postgresql+psycopg driver, then run the following inside that isolated checkout.

```sh
alembic upgrade head
python -m pytest -q
python -m pytest -q ../qa/privacy-readiness ../qa/recovery ../qa/performance ../qa/discovery-accuracy
```

### Frontend

From `frontend`, use Node 22 and npm.

```sh
npm ci
npm run typecheck
node --experimental-strip-types --test src/workspace/workspace.test.mjs
npm run build
npm audit --audit-level=high
```

If adding a bundled dependency, review its license and update `frontend/notices.mjs`. Check light and dark themes, narrow screens and keyboard navigation. Use synthetic records in screenshots.

### Integration

The pull request workflows exercise isolated Compose stacks, Playwright, backup restoration and the Windows helper. [Discovery QA](qa/discovery/README.md) makes a live public search. Do not run CI smoke or restore scripts on a personal database. Never submit an application or send a real message as a test.

Include exact checks run and evidence of any remaining failures. Report sensitive issues [privately](SECURITY.md).
