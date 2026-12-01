"""Probe the configured application without sending mail or enrolling providers."""

import argparse
import os
import sys
from pathlib import Path
from uuid import UUID, uuid4


def app_check(host):
    from django.test import Client

    response = Client().get("/", HTTP_HOST=host, secure=True)
    return response.status_code == 200


def database_check(require_tls):
    from django.db import connection
    from django.db.migrations.executor import MigrationExecutor

    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT current_setting('server_version_num')::int, "
            "COALESCE((SELECT ssl FROM pg_stat_ssl WHERE pid = pg_backend_pid()), false), "
            "EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'pg_trgm')"
        )
        version, tls, trigrams = cursor.fetchone()
    executor = MigrationExecutor(connection)
    pending = executor.migration_plan(executor.loader.graph.leaf_nodes())
    return (
        version // 10000 == 17 and trigrams and (tls or not require_tls) and not pending
    )


def storage_check(alias):
    from django.core.files.base import ContentFile
    from django.core.files.storage import storages

    storage = storages[alias]
    data = uuid4().bytes
    name = storage.save(f"preflight-{uuid4().hex}.bin", ContentFile(data))
    try:
        with storage.open(name, "rb") as probe:
            return probe.read(17) == data
    finally:
        storage.delete(name)


def smtp_check():
    from django.core.mail import get_connection

    with get_connection() as mail:
        return bool(getattr(mail, "connection", None))


def check_worker(job_id):
    from apps.jobs.models import BackgroundJob

    return BackgroundJob.objects.filter(
        pk=job_id,
        kind="ops-smoke",
        owner__isnull=True,
        state=BackgroundJob.State.SUCCEEDED,
    ).exists()


def probe(label, operation):
    try:
        passed = bool(operation())
    except Exception:
        passed = False
    print(f"{label} {'PASS' if passed else 'FAIL'}")
    return passed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--local", action="store_true", help="Allow a local non-TLS test database."
    )
    parser.add_argument(
        "--smtp", action="store_true", help="Check authenticated SMTP connection."
    )
    worker = parser.add_mutually_exclusive_group()
    worker.add_argument("--enqueue-worker", action="store_true")
    worker.add_argument("--worker-id", type=UUID)
    arguments = parser.parse_args()
    import django

    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.production")
    try:
        django.setup()
    except Exception:
        print("Configuration FAIL")
        return 1
    from django.conf import settings
    from django.core.management import call_command

    if not arguments.local and settings.SETTINGS_MODULE != "config.settings.production":
        print("Production settings FAIL")
        return 1
    if not arguments.local:
        try:
            call_command("check", deploy=True, fail_level="WARNING")
        except Exception:
            print("Django deploy check FAIL")
            return 1
    host = settings.ALLOWED_HOSTS[0] if settings.ALLOWED_HOSTS else "localhost"
    results = [
        probe("Application", lambda: app_check(host)),
        probe("PostgreSQL", lambda: database_check(require_tls=not arguments.local)),
        probe("Private storage", lambda: storage_check("private")),
        probe("Erasure journal", lambda: storage_check("erasure")),
    ]
    if not all(results):
        return 1
    if arguments.smtp and not probe("SMTP authentication", smtp_check):
        return 1
    if arguments.enqueue_worker:
        from apps.jobs.services import enqueue

        try:
            queued = enqueue("ops-smoke", 1, f"ops-smoke:{uuid4().hex}")
        except Exception:
            print("Worker queue FAIL")
            return 1
        print(f"Worker probe queued {queued.pk}")
    if arguments.worker_id and not probe(
        "Worker execution", lambda: check_worker(arguments.worker_id)
    ):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
