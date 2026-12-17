import json
from functools import partial
from secrets import token_urlsafe

import httpx
import pytest
from django.core.mail import send_mail


def _configure(settings, monkeypatch, handler):
    token = token_urlsafe(32)
    settings.EMAIL_BACKEND = "apps.accounts.email_backend.MailerSendEmailBackend"
    settings.EMAIL_TIMEOUT = 5
    settings.DEFAULT_FROM_EMAIL = "accounts@example.test"
    settings.LOKAM_MAILERSEND_API_TOKEN = token
    client = partial(httpx.Client, transport=httpx.MockTransport(handler))
    monkeypatch.setattr("apps.accounts.email_backend.httpx.Client", client)
    return token


def test_mailersend_queues_a_plain_account_message(settings, monkeypatch):
    def handler(request):
        assert request.method == "POST"
        assert str(request.url) == "https://api.mailersend.com/v1/email"
        assert request.headers["Authorization"] == f"Bearer {token}"
        assert json.loads(request.content) == {
            "from": {"email": "accounts@example.test"},
            "to": [{"email": "recipient@example.test"}],
            "subject": "Verify your email",
            "text": "Test confirmation link",
        }
        return httpx.Response(202, headers={"x-message-id": "fixture-id"})

    token = _configure(settings, monkeypatch, handler)
    assert (
        send_mail(
            "Verify your email",
            "Test confirmation link",
            None,
            ["recipient@example.test"],
        )
        == 1
    )


@pytest.mark.parametrize(
    "status, headers, body",
    [
        (429, {}, "Private provider response"),
        (202, {"x-message-id": "fixture-id", "x-send-paused": "true"}, ""),
        (202, {"x-message-id": "fixture-id"}, '{"warnings":["suppressed"]}'),
        (202, {}, ""),
    ],
)
def test_mailersend_rejects_unconfirmed_delivery(
    settings, monkeypatch, status, headers, body
):
    def handler(request):
        return httpx.Response(status, headers=headers, text=body)

    _configure(settings, monkeypatch, handler)
    with pytest.raises(OSError, match="^The email provider did not confirm queuing"):
        send_mail("Verify", "Fixture", None, ["recipient@example.test"])
