# Lokam

A personal website for things you keep coming back to.

Say you save a novel, write down a thought about it, and later find its
film adaptation. Lokam gives the novel one catalogue record, gives you
your own private save, and connects the novel to the film with a source
you can inspect. You can put either item on a page of your personal site
when you decide to share it.

That little loop is the project. Save something, keep your context, and
find the next thing through a connection you can explain.

## Run it

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and
[PostgreSQL 17](https://www.postgresql.org/download/). The development
branch contains the full implementation and the latest staging fixes.

```sh
git clone --branch feat/history https://github.com/2200032691cseh-sys/lokam.git
cd lokam
uv python install 3.13
uv sync --locked
```

Copy `.env.example` to `.env` with `cp .env.example .env` or, in PowerShell,
`Copy-Item .env.example .env`.

In an administrative `psql` session, create the local role and database.
The role needs `CREATEDB` because pytest creates its own database.

```sql
CREATE ROLE lokam LOGIN CREATEDB;
\password lokam
CREATE DATABASE lokam OWNER lokam;
```

Set `LOKAM_DB_PASSWORD` and a unique `LOKAM_SECRET_KEY` in `.env`.

```sh
uv run --locked --env-file .env python manage.py migrate
uv run --locked --env-file .env python manage.py runserver
```

Open <http://127.0.0.1:8000/>, sign up, and run the worker in another
terminal. The verification link prints there. Run the command again
after queuing more work.

```sh
uv run --locked --env-file .env python manage.py run_jobs --limit 20 --seconds 60
```

## Read the code

The app is Django 5.2 on Python 3.13 and PostgreSQL 17. The interface is
server-rendered HTML with small JavaScript enhancements. Four pieces
explain most of the design.

| Start here | What to look for |
|---|---|
| [Catalogue services](https://github.com/2200032691cseh-sys/lokam/blob/feat/history/apps/catalogue/services.py) | Shared records and provenance have their own lifecycle. One person's notes and saves live in the library. |
| [Search services](https://github.com/2200032691cseh-sys/lokam/blob/feat/history/apps/search/services.py) | Visibility comes before ranking and counting. PostgreSQL handles identifiers, text search, and trigram matches. |
| [Job services](https://github.com/2200032691cseh-sys/lokam/blob/feat/history/apps/jobs/services.py) | A worker claims a job under a row lock, then does the work outside the transaction. It needs the active lease to record completion. |
| [Recovery guide](docs/recovery.md) | An encrypted backup carries a database dump and checksummed media. Restore runs in isolation and applies the erasure journal before serving requests. |

## What we’ve measured

Railway runs a password-protected staging copy with Neon PostgreSQL.
Staging drills covered rollback, staff MFA, private media processing,
and owner-only export. A retained synthetic media backup restored in
11.42 seconds and passed checksum and erasure replay checks.

Search still needs work. One trace of a warm signed-in request spent
709 of 728 ms in SQL. Combining the first catalogue page and result
count saved a round trip and improved the paired SQL measurement.
The subsequent hosted load test still missed the 500 ms search target.
The [progress log](https://github.com/2200032691cseh-sys/lokam/blob/feat/history/docs/progress.md)
has the measurements and the
[launch checklist](https://github.com/2200032691cseh-sys/lokam/blob/feat/history/tasks/README.md#what-is-pending-before-launch)
tracks email delivery, scheduling, durable media recovery, accessibility,
and the other open release checks.

## Verify a change

```sh
uv run --locked --env-file .env pytest
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked python scripts/check_docs.py
```

[Architecture](docs/architecture.md) · [Testing](docs/testing.md) ·
[Contributing](CONTRIBUTING.md) · [Security reporting](SECURITY.md)
