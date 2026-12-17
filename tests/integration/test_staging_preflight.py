import importlib
import sys
from secrets import token_urlsafe

import pytest
from django.core.exceptions import ImproperlyConfigured
from django.core.management import call_command

from apps.jobs.services import claim, enqueue, finish
from scripts.deployment.preflight import (
    app_check,
    check_worker,
    database_check,
    storage_check,
)


def test_lok_060_collectstatic_builds_manifest_for_vendored_leaflet(settings, tmp_path):
    from django.core.files.storage import storages

    settings.STATIC_ROOT = tmp_path
    settings.STORAGES = {
        **settings.STORAGES,
        "staticfiles": {
            "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
        },
    }
    call_command("collectstatic", interactive=False, verbosity=0)
    hashed = storages["staticfiles"].stored_name("vendor/leaflet/leaflet.js")
    assert hashed != "vendor/leaflet/leaflet.js"
    assert (tmp_path / hashed).is_file()


def test_lok_060_production_configuration_requires_distinct_storage(
    monkeypatch, tmp_path
):
    values = {
        "LOKAM_SECRET_KEY": token_urlsafe(48),
        "LOKAM_ALLOWED_HOSTS": "lokam.example.test",
        "LOKAM_PUBLIC_ORIGIN": "https://lokam.example.test",
        "LOKAM_DB_HOST": "db.example.test",
        "LOKAM_DB_USER": "fixture",
        "LOKAM_DB_NAME": "fixture",
        "LOKAM_DB_PASSWORD": token_urlsafe(18),
        "LOKAM_PRIVATE_STORAGE_ROOT": str(tmp_path / "private"),
        "LOKAM_ERASURE_JOURNAL": str(tmp_path / "private" / "journal"),
        "LOKAM_SMTP_HOST": "smtp.example.test",
        "LOKAM_SMTP_USER": "fixture",
        "LOKAM_SMTP_PASSWORD": token_urlsafe(18),
        "LOKAM_DEFAULT_FROM_EMAIL": "service@example.test",
    }
    for name, value in values.items():
        monkeypatch.setenv(name, value)
    monkeypatch.delenv("LOKAM_DB_CONN_MAX_AGE", raising=False)
    monkeypatch.setenv("LOKAM_EMAIL_TRANSPORT", "smtp")
    key = "config.settings.production"
    try:
        with pytest.raises(ImproperlyConfigured, match="must be separate"):
            importlib.import_module(key)
        monkeypatch.setenv("LOKAM_ERASURE_JOURNAL", str(tmp_path / "journal"))
        config = importlib.import_module(key)
        assert config.DATABASES["default"]["OPTIONS"]["sslmode"] == "verify-full"
        assert config.EMAIL_USE_TLS and config.SESSION_COOKIE_SECURE
        assert config.STORAGES["staticfiles"]["BACKEND"].startswith("whitenoise.")
        assert config.DATABASES["default"]["CONN_MAX_AGE"] == 0
        assert not config.DATABASES["default"]["CONN_HEALTH_CHECKS"]
        monkeypatch.setenv("LOKAM_DB_CONN_MAX_AGE", "30")
        importlib.reload(config)
        assert config.DATABASES["default"]["CONN_MAX_AGE"] == 30
        assert config.DATABASES["default"]["CONN_HEALTH_CHECKS"]
        monkeypatch.setenv("LOKAM_DB_CONN_MAX_AGE", "61")
        with pytest.raises(ImproperlyConfigured, match="between 0 and 60"):
            importlib.reload(config)
    finally:
        sys.modules.pop(key, None)


@pytest.mark.django_db
def test_lok_060_local_probe_checks_database_storage_and_leased_worker(
    settings, tmp_path
):
    settings.STORAGES = {
        **settings.STORAGES,
        **{
            name: {
                "BACKEND": "django.core.files.storage.FileSystemStorage",
                "OPTIONS": {"location": tmp_path / name},
            }
            for name in ("private", "erasure")
        },
    }
    assert app_check("testserver")
    assert database_check(require_tls=False)
    for name in ("private", "erasure"):
        assert storage_check(name)
        assert not list((tmp_path / name).iterdir())
    queued = enqueue("ops-smoke", 1, "test-ops-smoke")
    assert not check_worker(queued.pk)
    leased = claim()
    assert leased.pk == queued.pk
    call_command("execute_job", str(leased.pk), str(leased.lease_token))
    assert finish(leased)
    assert check_worker(queued.pk)
