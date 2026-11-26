import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from apps.accounts.middleware import SESSION_GENERATION_KEY
from apps.catalogue.models import CatalogueItem, ItemKind
from apps.core.policies import Visibility
from apps.libraries.models import UserItem
from apps.profiles.models import PageKey
from apps.profiles.services import create_profile, update_page


@pytest.mark.django_db
def test_lok_051_overlap_uses_only_explicit_public_saves(client):
    users = get_user_model()
    host, visitor = [
        users.objects.create_user(
            username=name, email=f"{name}@example.test", email_verified=True
        )
        for name in ("host", "visitor")
    ]
    for user in (host, visitor):
        profile = create_profile(user)
        profile.visibility = Visibility.PUBLIC
        profile.save(update_fields=["visibility"])
        for key in (PageKey.HOME, PageKey.BOOKS):
            update_page(user, key, enabled=True, visibility=Visibility.PUBLIC)
    shared, hidden = [
        CatalogueItem.objects.create(title=title, kind=ItemKind.BOOK, is_public=True)
        for title in ("Shared public title", "Hidden overlap title")
    ]
    for user in (host, visitor):
        UserItem.objects.create(owner=user, item=shared, visibility=Visibility.PUBLIC)
        UserItem.objects.create(owner=user, item=hidden)

    def login(user):
        client.force_login(user)
        session = client.session
        session[SESSION_GENERATION_KEY] = user.session_generation
        session.save()

    url = reverse("profiles:home", args=[host.username])
    assert not client.get(url).context["shared_interests"]
    login(visitor)
    assert not client.get(url).context["shared_interests"]
    login(host)
    result = client.post(
        reverse("profiles:settings"),
        {"visibility": Visibility.PUBLIC, "show_shared_interests": "on"},
    )
    assert result.status_code == 302
    login(visitor)
    shown = client.get(url)
    assert shown.context["shared_interests"] == [shared]
    assert hidden.title.encode() not in shown.content
    update_page(visitor, PageKey.BOOKS, enabled=False, visibility=Visibility.PUBLIC)
    assert b"Public interests you share" not in client.get(url).content
