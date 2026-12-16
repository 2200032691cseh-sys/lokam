import pytest
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import Client
from django.urls import reverse

from apps.accounts.middleware import SESSION_GENERATION_KEY
from apps.catalogue.models import CatalogueItem, ItemKind
from apps.collections.models import BucketListItem
from apps.core.policies import Visibility
from apps.profiles.models import PageKey
from apps.profiles.services import create_profile, update_page


@pytest.mark.django_db
def test_lok_036_bucket_targets_order_optional_state_and_revocation(client):
    owner = get_user_model().objects.create_user(
        username="traveller", email="traveller@example.test", email_verified=True
    )
    profile = create_profile(owner)
    profile.visibility = Visibility.PUBLIC
    profile.save(update_fields=["visibility"])
    update_page(owner, PageKey.BUCKET_LIST, enabled=True, visibility=Visibility.PUBLIC)
    client.force_login(owner)
    session = client.session
    session[SESSION_GENERATION_KEY] = owner.session_generation
    session.save()
    new = reverse("collections:bucket-new")
    kinds = [
        ItemKind.PLACE,
        ItemKind.BOOK,
        ItemKind.BOOK_EDITION,
        ItemKind.MOVIE,
        ItemKind.SHOW,
        ItemKind.ACTIVITY,
        ItemKind.CULTURE,
        ItemKind.LANGUAGE,
        ItemKind.LEARNING,
    ]
    for position, kind in enumerate(kinds, start=1):
        item = CatalogueItem.objects.create(
            kind=kind, title=f"Aspiration {kind.label}", is_public=True
        )
        data = {
            "catalogue_id": item.public_id,
            "position": position,
            "visibility": "private",
        }
        response = client.post(new, data)
        assert response.status_code == 302
        assert client.post(new, data).url == response.url
    assert BucketListItem.objects.filter(owner=owner).count() == len(kinds)
    invalid = CatalogueItem.objects.create(
        kind=ItemKind.PERSON, title="Unrelated person", is_public=True
    )
    assert (
        "title"
        in client.post(
            new,
            {"catalogue_id": invalid.public_id, "position": 1, "visibility": "public"},
        )
        .context["form"]
        .errors
    )
    first = BucketListItem.objects.get(catalogue_item__kind=ItemKind.PLACE)
    edit = reverse("collections:bucket-edit", args=[first.public_id])
    assert set(client.get(edit).context["form"].fields) == {
        "title",
        "position",
        "fulfilled",
        "visibility",
        "catalogue_id",
    }
    assert (
        client.post(
            edit, {"position": 2, "visibility": "public", "fulfilled": "on"}
        ).status_code
        == 302
    )
    assert (
        client.post(
            new, {"title": "A custom aspiration", "position": 0, "visibility": "public"}
        ).status_code
        == 302
    )
    visitor = Client()
    page = reverse("profiles:page", args=[owner.username, PageKey.BUCKET_LIST])
    html = visitor.get(page).content.decode()
    assert html.index("A custom aspiration") < html.index(first.display_title)
    assert "Fulfilled" in html and "Aspiration Film" not in html
    assert visitor.get(edit).status_code == 302
    first.catalogue_item.is_public = False
    first.catalogue_item.save(update_fields=["is_public"])
    assert first.display_title not in visitor.get(page).content.decode()
    update_page(owner, PageKey.BUCKET_LIST, enabled=False, visibility=Visibility.PUBLIC)
    assert visitor.get(page).status_code == 404
    with pytest.raises(IntegrityError), transaction.atomic():
        BucketListItem.objects.create(owner=owner)
