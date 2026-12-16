# Lokam

Lokam is a personal website and discovery app for the things you want to
remember across books, film, music, history, culture, and travel. Save a book
with your own notes, add it to a collection, and follow its credited
connections to a film or another subject. Share the pages you choose to
publish. A new profile starts private.

## What you can do

- **Keep a personal library.** Search the shared catalogue or enter a title by
  hand. Save items, record notes, and organize them into collections.
- **Build a personal site.** Use profile pages, memories, and a timeline to
  tell your story. Set visibility per page and preview what a visitor can see.
- **Find connections.** Discover draws from sourced relationships, shared
  subjects, and saved interests. Editorial links retain their source records.
- **Take your data with you.** Preview an import before confirming it,
  download a versioned JSON export, or request account erasure.

Lokam runs on password-protected Railway staging with Neon PostgreSQL.
The public launch remains gated on email delivery, recurring workers,
durable media recovery, accessibility review, and performance acceptance.
The [launch checklist](tasks/README.md#what-is-pending-before-launch) records
the open items and the [progress log](docs/progress.md) links the evidence.

## Run it locally

You’ll need Python 3.13, [uv](https://docs.astral.sh/uv/getting-started/installation/),
and [PostgreSQL 17](https://www.postgresql.org/download/).

```sh
git clone https://github.com/2200032691cseh-sys/lokam.git
cd lokam
git switch feat/history
uv python install 3.13
uv sync --locked
```

Copy `.env.example` to `.env`. In PowerShell, run
`Copy-Item .env.example .env`. On Linux or macOS, run `cp .env.example .env`.

In `psql`, connect as a PostgreSQL administrator and create a local role and
database. The role needs `CREATEDB` so pytest can create its test database.

```sql
CREATE ROLE lokam LOGIN CREATEDB;
\password lokam
CREATE DATABASE lokam OWNER lokam;
```

Put the password you just set in `LOKAM_DB_PASSWORD` and set a unique
`LOKAM_SECRET_KEY` in the ignored `.env` file. Then start Django.

```sh
uv run --locked --env-file .env python manage.py migrate
uv run --locked --env-file .env python manage.py runserver
```

Open <http://127.0.0.1:8000/>. After signing up, run the worker in a second
terminal. Development prints verification and recovery links to that
terminal. Run the command again when you queue more work.

```sh
uv run --locked --env-file .env python manage.py run_jobs --limit 20 --seconds 60
```

## How it’s built

Lokam is a modular Django application on PostgreSQL 17. The HTML comes from
Django templates, with vanilla JavaScript where it improves interaction.
Gunicorn serves staging, and WhiteNoise serves versioned static files.

- **Catalogue and identity.** Canonical records and source references
  belong to the shared catalogue. Saves, notes, and sharing choices belong
  to individual accounts. Search applies visibility before ranking or counting.
- **Search.** PostgreSQL handles exact identifiers, token search, and
  trigram matching. The first catalogue page fetches its rows and exact count
  in one statement. Staging traces measured database round-trip overhead
  and the performance target remains open.
- **Background jobs.** Workers claim jobs with PostgreSQL row locks and
  commit a lease before processing outside the transaction. Completion
  requires the active lease, so an expired worker cannot finalize a newer claim.
- **Recovery.** Encrypted bundles carry a database dump, media files, and
  checksum manifests. Restore runs in isolation and replays the erasure journal
  before the recovered data can serve requests.

Read the [architecture](docs/architecture.md), [database design](docs/database.md),
and [invariants](docs/invariants.md) for the decisions behind those boundaries.

## Verify a change

```sh
uv run --locked --env-file .env pytest
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked python scripts/check_docs.py
```

The test configuration uses an isolated PostgreSQL test database and
in-memory email. GitHub Actions runs the repository and application checks
on pull requests. The [testing guide](docs/testing.md) explains the opt-in
browser, accessibility, restore, performance, and live-provider checks.

[Contributing](CONTRIBUTING.md) · [Security reporting](SECURITY.md) ·
[Deployment](docs/deployment.md) · [Backup and recovery](docs/recovery.md)
