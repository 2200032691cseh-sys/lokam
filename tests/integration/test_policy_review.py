import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from apps.accounts.middleware import SESSION_GENERATION_KEY


@pytest.mark.django_db
def test_lok_059_policy_drafts_and_support_routes_are_staff_scoped(client):
    user = get_user_model().objects.create_user(
        username="reviewer", email="reviewer@example.test", email_verified=True
    )
    help_url = reverse("policy-review", args=["help"])
    assert client.get(help_url).status_code == 404
    client.force_login(user)
    session = client.session
    session[SESSION_GENERATION_KEY] = user.session_generation
    session.save()
    assert client.get(help_url).status_code == 404
    user.is_staff = True
    user.save(update_fields=["is_staff"])
    for slug in ("help", "about", "privacy", "terms", "community", "credits"):
        path = reverse("policy-review", args=[slug])
        response = client.get(path)
        assert response.status_code == 200
        assert b"Draft for review." in response.content
        assert "no-store" in response["Cache-Control"]
        assert client.post(path).status_code == 405
    assert client.get(reverse("policy-review", args=["missing"])).status_code == 404
    assert reverse("moderation:appeals").encode() in client.get(help_url).content
