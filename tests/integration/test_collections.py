import pytest
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import Client
from django.urls import reverse

from apps.accounts.middleware import SESSION_GENERATION_KEY
from apps.catalogue.models import CatalogueItem, ItemKind
from apps.collections.models import Bookmark, Collection, CollectionItem
from apps.core.policies import Visibility
from apps.libraries.services import save_item
from apps.media.models import AssetState, MediaAsset
from apps.profiles.models import PageKey
from apps.profiles.services import create_profile, update_page


def member(username):
    user = get_user_model().objects.create_user(
        username=username, email=f"{username}@example.test", email_verified=True
    )
    profile = create_profile(user)
    client = Client()
    client.force_login(user)
    session = client.session
    session[SESSION_GENERATION_KEY] = user.session_generation
    session.save()
    return client, profile


@pytest.mark.django_db
def test_lok_034_cross_domain_order_visibility_and_bookmark_revocation():
    owner, profile = member("organizer")
    visitor, visitor_profile = member("collector")
    profile.visibility = Visibility.PUBLIC
    profile.save(update_fields=["visibility"])
    update_page(
        profile.user, PageKey.COLLECTIONS, enabled=True, visibility=Visibility.PUBLIC
    )
    book = CatalogueItem.objects.create(
        kind=ItemKind.BOOK, title="A published book", is_public=True
    )
    place = CatalogueItem.objects.create(
        kind=ItemKind.PLACE, title="A public destination", is_public=True
    )
    private = CatalogueItem.objects.create(
        kind=ItemKind.HISTORY, owner=profile.user, title="An owner-only question"
    )
    saved = save_item(profile.user, private)
    stranger_saved = save_item(visitor_profile.user, place)
    created = owner.post(
        reverse("collections:new"),
        {
            "title": "A cross-domain example",
            "description": "A short description.",
            "visibility": "public",
        },
    )
    assert created.status_code == 302
    collection = Collection.objects.get(owner=profile.user)
    add = reverse("collections:add-entry", args=[collection.public_id])
    for item in (book, place, book):
        assert owner.post(add, {"catalogue_id": item.public_id}).status_code == 302
    assert owner.post(add, {"saved_item": saved.pk}).status_code == 302
    assert (
        "saved_item"
        in owner.post(add, {"saved_item": stranger_saved.pk})
        .context["entry_form"]
        .errors
    )
    assert (
        "saved_item"
        in owner.post(add, {"catalogue_id": private.public_id})
        .context["entry_form"]
        .errors
    )
    assert collection.entries.count() == 3
    entry = collection.entries.get(catalogue_item=place)
    change = reverse("collections:change-entry", args=[collection.public_id, entry.pk])
    assert owner.post(change, {"action": "up"}).status_code == 302
    public = reverse("collections:detail", args=[collection.public_id])
    assert private.title in owner.get(public).content.decode()
    assert (
        private.title not in owner.get(public, {"preview": "public"}).content.decode()
    )
    html = visitor.get(public).content.decode()
    assert html.index(place.title) < html.index(book.title)
    assert private.title not in html
    assert (
        collection.title in visitor.get(reverse("discovery:discover")).content.decode()
    )
    bookmark = reverse("collections:bookmark", args=[collection.public_id])
    for _ in range(2):
        assert visitor.post(bookmark, {"action": "add"}).status_code == 302
    assert (
        Bookmark.objects.filter(
            owner=visitor_profile.user, collection=collection
        ).count()
        == 1
    )
    index = reverse("collections:index")
    assert collection.title in visitor.get(index).content.decode()
    update_page(
        profile.user, PageKey.COLLECTIONS, enabled=False, visibility=Visibility.PUBLIC
    )
    assert collection.title not in visitor.get(index).content.decode()
    assert (
        collection.title
        not in visitor.get(reverse("discovery:discover")).content.decode()
    )
    assert visitor.get(public).status_code == 404
    assert visitor.post(bookmark, {"action": "remove"}).status_code == 302
    assert not Bookmark.objects.filter(owner=visitor_profile.user).exists()
    with pytest.raises(IntegrityError), transaction.atomic():
        CollectionItem.objects.create(collection=collection, position=15)


@pytest.mark.django_db
def test_lok_034_collection_cover_requires_owner_and_share_opt_in(tmp_path, settings):
    settings.STORAGES = {
        **settings.STORAGES,
        "private": {
            "BACKEND": "django.core.files.storage.FileSystemStorage",
            "OPTIONS": {"location": tmp_path},
        },
    }
    owner, profile = member("curator")
    visitor, visitor_profile = member("viewer")
    profile.visibility = Visibility.PUBLIC
    profile.save(update_fields=["visibility"])
    update_page(
        profile.user, PageKey.COLLECTIONS, enabled=True, visibility=Visibility.PUBLIC
    )
    asset = MediaAsset.objects.create(
        owner=profile.user,
        description="Collection cover",
        state=AssetState.READY,
        reserved_bytes=12,
        input_bytes=12,
        input_key="unprocessed",
        variants={"small": {"key": "cover.webp", "width": 12, "height": 12}},
    )
    other = MediaAsset.objects.create(
        owner=visitor_profile.user,
        description="Other cover",
        state=AssetState.READY,
        reserved_bytes=12,
        input_bytes=12,
        input_key="other-unprocessed",
    )
    (tmp_path / "cover.webp").write_bytes(b"Processed file fixture")
    form = reverse("collections:new")
    data = {"title": "A collection with photos", "visibility": "public"}
    assert (
        "cover" in owner.post(form, {**data, "cover": other.pk}).context["form"].errors
    )
    response = owner.post(form, {**data, "cover": asset.pk})
    assert response.status_code == 302
    collection = Collection.objects.get(owner=profile.user)
    cover = reverse("collections:cover", args=[collection.public_id])
    assert visitor.get(cover).status_code == 404
    assert (
        owner.post(
            response.url, {**data, "cover": asset.pk, "share_cover": "on"}
        ).status_code
        == 302
    )
    result = visitor.get(cover)
    assert result.status_code == 200 and "no-store" in result.headers["Cache-Control"]
    assert b"".join(result.streaming_content) == b"Processed file fixture"
    assert (
        owner.post(
            response.url,
            {**data, "visibility": "private", "cover": asset.pk, "share_cover": "on"},
        ).status_code
        == 302
    )
    assert visitor.get(cover).status_code == 404
