import json
from datetime import timedelta
from io import StringIO
from secrets import token_urlsafe

import pytest
from django.core import signing
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import OperationalError
from django.http import HttpResponse
from django.test import RequestFactory, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import AuthThrottle
from apps.integrations.models import ProviderSyncState
from apps.jobs.models import BackgroundJob
from apps.operations import health, middleware


@pytest.mark.django_db
def test_lok_062_health_and_local_responder_alert(client, tmp_path, monkeypatch):
    assert client.get(reverse("health-live")).content == b"ok\n"
    assert client.get(reverse("health-ready")).content == b"ok\n"
    with monkeypatch.context() as patch:

        def unavailable():
            raise OperationalError("private database details")

        patch.setattr(health.connection, "cursor", unavailable)
        response = client.get(reverse("health-ready"))
        assert response.status_code == 503 and response.content == b"unavailable\n"
    now = timezone.now()
    AuthThrottle.objects.create(
        key="fixture-internal-key", count=7, expires_at=now + timedelta(minutes=10)
    )
    ProviderSyncState.objects.create(
        provider="fixture", blocked_until=now + timedelta(minutes=10)
    )
    BackgroundJob.objects.create(
        kind="ops-smoke",
        object_id=1,
        dedup_key="fixture-internal-job",
        available_at=now - timedelta(minutes=10),
    )
    result, alert = StringIO(), tmp_path / "alert.json"
    with pytest.raises(CommandError, match="Operational alerts are open"):
        call_command(
            "monitor_operations",
            backup=tmp_path / "missing",
            responder="Local drill responder",
            alert_file=alert,
            stdout=result,
        )
    payload = json.loads(alert.read_text(encoding="utf-8"))
    assert payload["responder"] == "Local drill responder"
    assert set(payload["alerts"]) == {
        "auth_pressure_buckets",
        "provider_circuits",
        "job_lag",
        "backup_age",
    }
    assert "fixture-internal" not in result.getvalue()
    assert "fixture-internal" not in alert.read_text(encoding="utf-8")


def test_lok_062_error_signal_and_key_rotation_do_not_use_private_payloads(monkeypatch):
    emissions = []
    monkeypatch.setattr(middleware.logger, "warning", emissions.append)
    request = RequestFactory().get("/secret-fixture/?private=hidden")
    handler = middleware.record_operational_response(
        lambda request: HttpResponse(status=500)
    )
    assert handler(request).status_code == 500
    assert set(json.loads(emissions[0])) == {"event", "status", "duration_ms"}
    assert "secret-fixture" not in emissions[0]
    with override_settings(SECRET_KEY=token_urlsafe(48), SECRET_KEY_FALLBACKS=[]):
        signed = signing.dumps("fixture")
    with override_settings(SECRET_KEY=token_urlsafe(48), SECRET_KEY_FALLBACKS=[]):
        with pytest.raises(signing.BadSignature):
            signing.loads(signed)
