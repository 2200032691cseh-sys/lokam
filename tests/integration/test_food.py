from uuid import uuid4

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.urls import reverse

from apps.accounts.middleware import SESSION_GENERATION_KEY
from apps.catalogue.models import CatalogueItem, CatalogueRelationship, ItemKind
from apps.libraries.models import UserItem
from apps.profiles.models import PageKey
from apps.profiles.services import create_profile


@pytest.mark.django_db
def test_lok_027_public_food_details_use_reviewed_context(client):
    dish_id = uuid4()
    culture = CatalogueItem.objects.create(
        kind=ItemKind.CULTURE, title="Regional culture", is_public=True
    )
    region = CatalogueItem.objects.create(
        kind=ItemKind.PLACE, title="Regional destination", is_public=True
    )
    for _ in range(2):
        call_command(
            "curate_food",
            dish_id,
            "dish",
            "Rice dish",
            ingredients="Rice and herbs",
            flavours="Herbal",
            textures="Soft",
            culture=culture.public_id,
            region=region.public_id,
            source="https://example.org/food",
            revision="1",
            rights="Citation only",
        )
    url = reverse("catalogue:detail", args=[dish_id])
    html = client.get(url).content.decode()
    assert "Rice and herbs" in html and "Herbal" in html and "Soft" in html
    assert culture.title not in html and region.title not in html
    edges = CatalogueRelationship.objects.filter(subject__public_id=dish_id)
    assert edges.count() == 2
    for edge in edges:
        assert edge.evidence.count() == 1
        call_command("verify_catalogue_edge", edge.pk, reviewed=True)
    html = client.get(url).content.decode()
    assert culture.title in html and region.title in html


@pytest.mark.django_db
def test_lok_027_private_recipe_notes_and_restaurant_filter(client):
    owner = get_user_model().objects.create_user(
        username="cook", email="cook@example.test", email_verified=True
    )
    create_profile(owner)
    client.force_login(owner)
    session = client.session
    session[SESSION_GENERATION_KEY] = owner.session_generation
    session.save()
    manual = reverse("libraries:manual")
    response = client.post(manual, {"kind": ItemKind.DISH, "title": "My dish"})
    assert response.status_code == 302
    saved = UserItem.objects.get(owner=owner, item__kind=ItemKind.DISH)
    data = {"state": "interest", "visibility": "private", "note": "Family lunch"}
    assert (
        "recipe_url"
        in client.post(
            response.url, {**data, "food-recipe_url": "ftp://example.org/recipe"}
        )
        .context["annotation_form"]
        .errors
    )
    assert (
        client.post(
            response.url,
            {
                **data,
                "food-recipe_url": "https://example.org/recipe",
                "food-ingredients": "Rice",
            },
        ).status_code
        == 302
    )
    assert saved.food_annotation.ingredients == "Rice"
    assert b"Open saved recipe" in client.get(response.url).content
    for title, subtype in (("Favourite restaurant", "restaurant"), ("A city", "city")):
        assert (
            client.post(
                manual, {"kind": ItemKind.PLACE, "title": title, "subtype": subtype}
            ).status_code
            == 302
        )
    page = reverse("profiles:page", args=[owner.username, PageKey.FOOD])
    html = client.get(page, {"food_type": ItemKind.PLACE}).content.decode()
    assert "Favourite restaurant" in html
    assert "A city" not in html and "My dish" not in html
    client.logout()
    assert client.get(page).status_code == 404
    assert (
        client.get(reverse("catalogue:detail", args=[saved.item.public_id])).status_code
        == 404
    )
