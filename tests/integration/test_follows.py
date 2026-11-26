import pytest
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.urls import reverse

from apps.accounts.middleware import SESSION_GENERATION_KEY
from apps.core.policies import Visibility
from apps.profiles.models import PageKey
from apps.profiles.services import create_profile
from apps.social.models import Follow


@pytest.mark.django_db
def test_lok_049_requests_mutual_access_and_revocation(client):
    users = get_user_model()
    owner, reader, outsider = [
        users.objects.create_user(
            username=name, email=f"{name}@example.test", email_verified=True
        )
        for name in ("owner", "reader", "outsider")
    ]
    profile = create_profile(owner)
    profile.visibility = Visibility.FOLLOWERS
    profile.save(update_fields=["visibility"])
    profile.pages.filter(key=PageKey.HOME).update(visibility=Visibility.FOLLOWERS)
    public = create_profile(reader)
    public.visibility = Visibility.PUBLIC
    public.save(update_fields=["visibility"])
    public.pages.filter(key=PageKey.HOME).update(visibility=Visibility.PUBLIC)
    url = reverse("social:connections")
    home = reverse("profiles:home", args=[owner.username])

    def login(member):
        client.force_login(member)
        session = client.session
        session[SESSION_GENERATION_KEY] = member.session_generation
        session.save()

    def change(action, username):
        assert (
            client.post(url, {"action": action, "username": username}).status_code
            == 302
        )

    assert client.get(url).status_code == 302
    login(reader)
    for _ in range(2):
        change("follow", owner.username)
    row = Follow.objects.get(follower=reader, target=owner)
    assert row.state == Follow.State.PENDING
    assert client.get(home).status_code == 404
    login(outsider)
    change("approve", reader.username)
    row.refresh_from_db()
    assert row.state == Follow.State.PENDING
    login(owner)
    for _ in range(2):
        change("approve", reader.username)
    change("follow", reader.username)
    assert Follow.objects.filter(state=Follow.State.ACCEPTED).count() == 2
    assert b"Mutual" in client.get(url).content
    login(reader)
    assert client.get(home).status_code == 200
    assert b"Followers" not in client.get(home).content
    with pytest.raises(IntegrityError), transaction.atomic():
        Follow.objects.create(
            follower=reader, target=reader, state=Follow.State.ACCEPTED
        )
    login(owner)
    change("remove", reader.username)
    login(reader)
    assert client.get(home).status_code == 404
