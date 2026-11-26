# Lokam

Lokam is a planned personal website and discovery tool for interests spread across books, film, music, history, culture and travel. It aims to give people one place to keep what they find and discover connections across subjects.

## Status

The local application supports registration and recovery with console email, private-by-default personal websites, a public catalogue, saved items, and related discoveries from verified links and shared subjects. Open Library and Wikidata supply book and screen metadata. See the [task index](tasks/README.md) for verified implementation progress.

The [development progress log](docs/progress.md) records the current branch, verification and next task.

## Architecture

The architecture uses Django 5.2 LTS, Python 3.13, PostgreSQL 17, Django templates and plain CSS. A shared catalogue holds canonical information. User-owned records hold saves, annotations and sharing preferences. PostgreSQL also supports search, graph relationships and bounded background work. See the [architecture](docs/architecture.md), [decision register](docs/decisions/README.md) and [database design](docs/database.md).

## Local setup and testing

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and [PostgreSQL 17](https://www.postgresql.org/download/windows/). Clone the repository, then install the locked development dependencies.

```powershell
uv python install 3.13
uv sync --locked
Copy-Item .env.example .env
```

Create the local database using an administrative PostgreSQL login. Run the following at a `psql` prompt. The local test runner needs `CREATEDB` to manage test databases.

```sql
CREATE ROLE lokam LOGIN CREATEDB;
\password lokam
CREATE DATABASE lokam OWNER lokam;
```

Set `LOKAM_DB_PASSWORD` and a unique `LOKAM_SECRET_KEY` in the ignored `.env` file. Keep PostgreSQL bound to loopback for local work. Development uses console email. Test the database login with `psql -h 127.0.0.1 -U lokam -d lokam -c "select 1"`. Run `uv run python scripts/check_docs.py` to verify the planning documents. The [testing plan](docs/testing.md) describes application checks.

```powershell
uv run --env-file .env python manage.py check
uv run --env-file .env pytest --ds=config.settings.test
uv run ruff check .
uv run ruff format --check .
```

Start the local app with `uv run --env-file .env python manage.py migrate` and `uv run --env-file .env python manage.py runserver`. Run `uv run --env-file .env python manage.py run_jobs` in another terminal to deliver pending account mail. Use the local origin in `.env` for links printed by the console backend.

## Deployment and limitations

The [deployment plan](docs/deployment.md) covers the proposed environment configuration, provider setup and release gates. The [recovery plan](docs/recovery.md) describes backup and restore requirements. Hosting, live integrations and application performance remain unverified.

See [contributing](CONTRIBUTING.md), [security reporting](SECURITY.md) and the [changelog](CHANGELOG.md).
