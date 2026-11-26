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
def test_lok_035_favourites_and_home_preview_reauthorize_origin_pages(client):
    owner = get_user_model().objects.create_user(
        username="reader", email="reader@example.test", email_verified=True
    )
    profile = create_profile(owner)
    profile.visibility = Visibility.PUBLIC
    profile.save(update_fields=["visibility"])
    for key in (PageKey.HOME, PageKey.FAVOURITES, PageKey.MOVIES, PageKey.BOOKS):
        update_page(owner, key, enabled=True, visibility=Visibility.PUBLIC)
    for kind, title in (
        (ItemKind.BOOK, "Book favourite"),
        (ItemKind.MOVIE, "Film favourite"),
    ):
        item = CatalogueItem.objects.create(kind=kind, title=title, is_public=True)
        UserItem.objects.create(
            owner=owner,
            item=item,
            favourite=True,
            feature_on_home=True,
            visibility=Visibility.PUBLIC,
        )
    custom = CatalogueItem.objects.create(
        owner=owner, kind=ItemKind.HISTORY, title="Personal favourite"
    )
    UserItem.objects.create(
        owner=owner, item=custom, favourite=True, note="Owner-only note"
    )
    url = reverse("profiles:page", args=[owner.username, PageKey.FAVOURITES])
    home = reverse("profiles:home", args=[owner.username])
    assert b"Book favourite" in client.get(url).content
    assert b"Personal favourite" not in client.get(url).content
    assert b"Film favourite" in client.get(home).content
    update_page(owner, PageKey.BOOKS, enabled=False, visibility=Visibility.PUBLIC)
    assert b"Book favourite" not in client.get(url, {"kind": ItemKind.BOOK}).content
    assert (
        b"Film favourite"
        in client.get(url, {"featured": "on", "query": "film"}).content
    )
    assert b"Book favourite" not in client.get(home).content
    client.force_login(owner)
    session = client.session
    session[SESSION_GENERATION_KEY] = owner.session_generation
    session.save()
    owner_page = client.get(url, {"order": "type"}).content
    assert b"Book favourite" in owner_page and b"Personal favourite" in owner_page
    assert b"Owner-only note" not in owner_page
    preview = client.get(url, {"preview": "public"}).content
    assert b"Book favourite" not in preview and b"Personal favourite" not in preview
    assert b"Film favourite" in preview
