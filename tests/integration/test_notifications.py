import pytest
from django.contrib.auth import get_user_model
from django.test import Client
from django.urls import reverse

from apps.accounts.middleware import SESSION_GENERATION_KEY
from apps.moderation.models import ModerationAction, Report
from apps.social.models import Notification
from apps.social.notifications import decision_notices


@pytest.mark.django_db
def test_lok_054_inbox_deduplicates_and_reauthorizes(client):
    users = get_user_model()
    reader, owner, outsider = [
        users.objects.create_user(
            username=name, email=f"{name}@example.test", email_verified=True
        )
        for name in ("reader", "owner", "outsider")
    ]

    def login(user):
        client.force_login(user)
        session = client.session
        session[SESSION_GENERATION_KEY] = user.session_generation
        session.save()

    inbox = reverse("social:notifications")
    connections = reverse("social:connections")
    assert Client().get(inbox).status_code == 302
    login(reader)
    for _ in range(2):
        client.post(connections, {"action": "follow", "username": owner.username})
    assert Notification.objects.filter(recipient=owner).count() == 1
    login(outsider)
    assert len(client.get(inbox).context["page_obj"]) == 0
    login(owner)
    response = client.get(inbox)
    assert b"New follow request from reader" in response.content
    assert "no-store" in response.headers["Cache-Control"]
    client.post(connections, {"action": "approve", "username": reader.username})
    assert len(client.get(inbox).context["page_obj"]) == 0
    login(reader)
    assert b"owner approved your follow request" in client.get(inbox).content

    report = Report.objects.create(
        reporter=reader,
        target_user=owner,
        category="spam",
        evidence="Restricted evidence",
    )
    decision = ModerationAction.objects.create(
        report=report, action="close", reason="Restricted reason"
    )
    for _ in range(2):
        decision_notices(decision, report)
    assert Notification.objects.filter(action=decision).count() == 2
    response = client.get(inbox)
    assert b"Moderation case updated" in response.content
    assert b"Restricted" not in response.content
    client.post(connections, {"action": "block", "username": owner.username})
    assert len(client.get(inbox).context["page_obj"]) == 0
    login(owner)
    assert len(client.get(inbox).context["page_obj"]) == 0
