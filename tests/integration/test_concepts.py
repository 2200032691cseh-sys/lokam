from uuid import uuid4

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.urls import reverse

from apps.accounts.middleware import SESSION_GENERATION_KEY
from apps.catalogue.models import CatalogueItem, CatalogueRelationship, ItemKind
from apps.libraries.models import UserItem
from apps.libraries.services import save_item
from apps.profiles.models import PageKey
from apps.profiles.services import create_profile


@pytest.mark.django_db
def test_lok_030_reviewed_concept_recommends_a_work_and_notes_stay_private(client):
    identifier = uuid4()
    work = CatalogueItem.objects.create(
        kind=ItemKind.BOOK, title="Introduction to ethics", is_public=True
    )
    for _ in range(2):
        call_command(
            "curate_concept",
            identifier,
            "school",
            "School fixture",
            scope_note="A cited overview.",
            related=[work.public_id],
            source="https://example.org/philosophy",
            revision="1",
            rights="Citation only",
        )
    item = CatalogueItem.objects.get(public_id=identifier)
    edge = CatalogueRelationship.objects.get(subject=item)
    assert edge.evidence.count() == 1
    owner = get_user_model().objects.create_user(
        username="thinker", email="thinker@example.test", email_verified=True
    )
    create_profile(owner)
    client.force_login(owner)
    session = client.session
    session[SESSION_GENERATION_KEY] = owner.session_generation
    session.save()
    save_item(owner, item)
    discovery = reverse("discovery:discover")
    assert work.title not in client.get(discovery).content.decode()
    call_command("verify_catalogue_edge", edge.pk, reviewed=True)
    assert work.title in client.get(discovery).content.decode()
    assert (
        "A cited overview."
        in client.get(reverse("catalogue:detail", args=[identifier])).content.decode()
    )
    response = client.post(
        reverse("libraries:manual"),
        {
            "kind": ItemKind.CONCEPT,
            "subtype": "question",
            "title": "Private question",
        },
    )
    assert response.status_code == 302
    saved = UserItem.objects.get(owner=owner, item__title="Private question")
    edit = reverse("libraries:edit", args=[saved.public_id])
    assert "rating" not in client.get(edit).context["form"].fields
    assert (
        client.post(
            edit,
            {
                "state": "interest",
                "visibility": "private",
                "note": "Private reflection test",
            },
        ).status_code
        == 302
    )
    assert "Private reflection test" not in client.get(discovery).content.decode()
    profile = reverse("profiles:page", args=[owner.username, PageKey.PHILOSOPHY])
    assert (
        "Private question"
        in client.get(profile, {"concept_type": "question"}).content.decode()
    )
    client.logout()
    assert client.get(profile).status_code == 404
    assert (
        client.get(reverse("catalogue:detail", args=[saved.item.public_id])).status_code
        == 404
    )
