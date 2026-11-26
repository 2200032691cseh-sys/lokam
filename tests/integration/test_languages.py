from uuid import uuid4

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.urls import reverse

from apps.accounts.middleware import SESSION_GENERATION_KEY
from apps.catalogue.models import CatalogueItem, ItemKind
from apps.libraries.models import LanguageEntry, UserItem
from apps.profiles.models import PageKey
from apps.profiles.services import create_profile


def sign_in(client, username):
    owner = get_user_model().objects.create_user(
        username=username, email=f"{username}@example.test", email_verified=True
    )
    create_profile(owner)
    client.force_login(owner)
    session = client.session
    session[SESSION_GENERATION_KEY] = owner.session_generation
    session.save()
    return owner


@pytest.mark.django_db
def test_lok_028_owner_unicode_entries_and_resource_links(client):
    owner = sign_in(client, "linguist")
    assert (
        client.post(
            reverse("libraries:manual"),
            {"kind": ItemKind.LANGUAGE, "subtype": "language", "title": "తెలుగు"},
        ).status_code
        == 302
    )
    saved = UserItem.objects.get(owner=owner)
    edit = reverse("libraries:edit", args=[saved.public_id])
    assert "rating" not in client.get(edit).context["form"].fields
    assert (
        client.post(edit, {"state": "known", "visibility": "private"}).status_code
        == 302
    )
    page = reverse("profiles:page", args=[owner.username, PageKey.LANGUAGES])
    assert "తెలుగు" in client.get(page, {"state": "known"}).content.decode()
    url = reverse("libraries:language-entries", args=[saved.public_id])
    assert (
        "url"
        in client.post(url, {"kind": "dictionary", "label": "Lexicon"})
        .context["form"]
        .errors
    )
    for _ in range(2):
        assert (
            client.post(
                url, {"kind": "phrase", "label": "స్వాగతం", "note": "Welcome"}
            ).status_code
            == 302
        )
    assert (
        client.post(
            url,
            {
                "kind": "dictionary",
                "label": "Lexicon",
                "url": "https://example.org/dictionary",
            },
        ).status_code
        == 302
    )
    assert saved.language_entries.count() == 2
    entry = saved.language_entries.get(kind="phrase")
    html = client.get(url).content.decode()
    assert (
        "<bdi>స్వాగతం</bdi>" in html and 'href="https://example.org/dictionary"' in html
    )
    remove = reverse(
        "libraries:remove-language-entry", args=[saved.public_id, entry.public_id]
    )
    with pytest.raises(IntegrityError), transaction.atomic():
        LanguageEntry.objects.create(
            saved_item=saved, kind="resource", label="Missing URL"
        )
    sign_in(client, "reader")
    assert client.get(url).status_code == 404
    assert client.post(remove).status_code == 404
    assert saved.language_entries.count() == 2


@pytest.mark.django_db
def test_lok_028_catalogue_preserves_script_metadata_and_citation(client):
    identifier = uuid4()
    for _ in range(2):
        call_command(
            "curate_language",
            identifier,
            "language",
            "Telugu",
            writing_system="Telugu script",
            script_sample="తెలుగు",
            source="https://example.org/language",
            revision="1",
            rights="Citation only",
        )
    item = CatalogueItem.objects.get(public_id=identifier)
    html = client.get(reverse("catalogue:detail", args=[identifier])).content.decode()
    assert "Telugu script" in html and '<dd dir="auto">తెలుగు</dd>' in html
    assert item.sources.count() == 1
