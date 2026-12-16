import pytest
from django.contrib.auth import get_user_model
from django.http import HttpResponse
from django.test import Client, RequestFactory
from django.urls import reverse

from apps.accounts.middleware import SESSION_GENERATION_KEY
from config.browser_security import content_security_policy


def test_lok_064_production_browser_policy_allows_only_expected_sources(settings):
    settings.LOKAM_PUBLIC_MAP_TILES = False
    request = RequestFactory().get("/")
    handler = content_security_policy(lambda request: HttpResponse())
    policy = handler(request)["Content-Security-Policy"]
    assert "script-src 'self';" in policy
    assert "object-src 'none';" in policy
    assert "frame-ancestors 'none';" in policy
    assert "form-action 'self'" in policy
    assert "tile.openstreetmap.org" not in policy
    settings.LOKAM_PUBLIC_MAP_TILES = True
    assert (
        "https://tile.openstreetmap.org"
        in content_security_policy(lambda request: HttpResponse())(request)[
            "Content-Security-Policy"
        ]
    )


@pytest.mark.django_db
def test_lok_064_sensitive_mutations_require_csrf_and_review_requires_staff():
    member = get_user_model().objects.create_user(
        username="member", email="member@example.test", email_verified=True
    )
    client = Client(enforce_csrf_checks=True)
    client.force_login(member)
    session = client.session
    session[SESSION_GENERATION_KEY] = member.session_generation
    session.save()
    for endpoint in (
        "portability:export",
        "portability:erase",
        "social:connections",
        "discovery:feedback",
    ):
        assert client.post(reverse(endpoint)).status_code == 403
    assert client.get(reverse("moderation:queue")).status_code == 403
    assert client.get(reverse("accounts:login"))["Referrer-Policy"] == "strict-origin"
