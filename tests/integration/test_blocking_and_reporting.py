import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from apps.accounts.middleware import SESSION_GENERATION_KEY
from apps.collections.models import Collection
from apps.core.policies import Visibility
from apps.moderation.models import Report
from apps.profiles.models import PageKey
from apps.profiles.services import create_profile, update_page
from apps.social.models import Follow


@pytest.mark.django_db
def test_lok_052_block_cancels_follows_and_suppresses_authenticated_surfaces(client):
    users = get_user_model()
    left, right = [
        users.objects.create_user(
            username=name, email=f"{name}@example.test", email_verified=True
        )
        for name in ("leftreader", "rightreader")
    ]
    for user in (left, right):
        profile = create_profile(user)
        profile.visibility = Visibility.PUBLIC
        profile.save(update_fields=["visibility"])
        for key in (PageKey.HOME, PageKey.COLLECTIONS):
            update_page(user, key, enabled=True, visibility=Visibility.PUBLIC)
    collection = Collection.objects.create(
        owner=right,
        scope=Collection.Scope.GENERAL,
        visibility=Visibility.PUBLIC,
        title="Coastal reading",
    )
    Follow.objects.create(follower=left, target=right, state=Follow.State.PENDING)
    Follow.objects.create(follower=right, target=left, state=Follow.State.ACCEPTED)

    def login(user):
        client.force_login(user)
        session = client.session
        session[SESSION_GENERATION_KEY] = user.session_generation
        session.save()

    connections = reverse("social:connections")
    right_home = reverse("profiles:home", args=[right.username])
    left_home = reverse("profiles:home", args=[left.username])
    shelf = reverse("collections:detail", args=[collection.public_id])
    report = reverse("social:report-profile", args=[right.username])
    suggest = reverse("search:suggest")
    login(left)
    assert client.get(report).status_code == 200
    for number in range(5):
        assert (
            client.post(
                report, {"category": "spam", "evidence": str(number)}
            ).status_code
            == 302
        )
    assert client.post(report, {"category": "spam", "evidence": "4"}).status_code == 302
    assert (
        client.post(report, {"category": "spam", "evidence": "new"})
        .context["form"]
        .non_field_errors()
    )
    assert Report.objects.filter(reporter=left, target_user=right).count() == 5

    for _ in range(2):
        client.post(connections, {"username": right.username, "action": "block"})
    assert not Follow.objects.exists()
    for path in (right_home, shelf, report):
        assert client.get(path).status_code == 404
    for scope, query in (("profiles", right.username), ("collections", "Coastal")):
        assert client.get(suggest, {"scope": scope, "query": query}).json() == {
            "suggestions": []
        }
    login(right)
    assert client.get(left_home).status_code == 404
    client.post(connections, {"username": left.username, "action": "follow"})
    assert not Follow.objects.exists()
    client.logout()
    assert client.get(right_home).status_code == 200
    login(left)
    client.post(connections, {"username": right.username, "action": "unblock"})
    assert client.get(right_home).status_code == 200
    assert not Follow.objects.exists()
