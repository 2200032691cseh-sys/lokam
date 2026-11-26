from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import CommandError
from django.urls import reverse
from django.utils import timezone

from apps.accounts.middleware import SESSION_GENERATION_KEY
from apps.catalogue.identifiers import Namespace
from apps.catalogue.models import (
    CatalogueItem,
    ItemKind,
    ItemPersonRole,
    Person,
    SourceProvider,
)
from apps.catalogue.services import bind_identifier, record_source
from apps.discovery.categories import CATEGORIES
from apps.discovery.models import ProviderSuggestion
from apps.integrations.learning_feeds import feed_links
from apps.libraries.services import save_item


@pytest.mark.django_db
def test_lok_041_typed_discovery_explains_separate_candidate_sources(client, settings):
    settings.LOKAM_TMDB_SUGGESTIONS_ENABLED = False
    patron = get_user_model().objects.create_user(
        username="reader", email="reader@example.test", email_verified=True
    )
    seed = CatalogueItem.objects.create(
        kind=ItemKind.MOVIE, title="Saved film", is_public=True
    )
    documentary = CatalogueItem.objects.create(
        kind=ItemKind.MOVIE,
        subtype="documentary",
        title="A documentary",
        is_public=True,
    )
    suggestion = CatalogueItem.objects.create(
        kind=ItemKind.MOVIE, title="A provider suggestion", is_public=True
    )
    podcast = CatalogueItem.objects.create(
        kind=ItemKind.LEARNING,
        subtype="podcast",
        title="An unexpected podcast",
        is_public=True,
    )
    author = Person.objects.create(
        item=CatalogueItem.objects.create(
            kind=ItemKind.PERSON, title="A public creator", is_public=True
        )
    )
    for title in (seed, documentary):
        ItemPersonRole.objects.create(
            item=title, person=author, role=ItemPersonRole.Role.DIRECTOR
        )
    for item, number in ((seed, "1001"), (suggestion, "1002")):
        bind_identifier(item, Namespace.TMDB_MOVIE, number)
    options = {
        "provider": SourceProvider.TMDB,
        "url": "https://www.themoviedb.org/movie/1001",
        "reference": "recommendation-list",
        "revision": "1",
        "rights": "Fixture citation",
    }
    with pytest.raises(CommandError):
        call_command(
            "record_provider_suggestion",
            seed.public_id,
            suggestion.public_id,
            **options,
        )
    for _ in range(2):
        call_command(
            "record_provider_suggestion",
            seed.public_id,
            suggestion.public_id,
            rights_reviewed=True,
            **options,
        )
    evidence = ProviderSuggestion.objects.get(seed=seed, target=suggestion)
    record_source(
        podcast,
        provider=SourceProvider.MANUAL,
        reference="title",
        revision="1",
        url="https://example.org/podcast",
        fields={"title"},
        licence="Citation only",
        show_credit=True,
    )
    save_item(patron, seed)
    path = reverse("discovery:discover")
    assert client.get(path).status_code == 302
    client.force_login(patron)
    session = client.session
    session[SESSION_GENERATION_KEY] = patron.session_generation
    session.save()
    assert b"A provider suggestion" not in client.get(path).content
    settings.LOKAM_TMDB_SUGGESTIONS_ENABLED = True
    response = client.get(path)
    assert len(response.context["categories"]) == 21 == len(CATEGORIES)
    results = {result.item: result for result in response.context["recommendations"]}
    assert results[documentary].method == "creator"
    assert results[suggestion].method == "provider"
    assert (
        "TMDB suggests" in results[suggestion].reason
        and results[suggestion].source_url == options["url"]
    )
    assert [
        row.item
        for row in client.get(path, {"category": "documentaries"}).context[
            "recommendations"
        ]
    ] == [documentary]
    assert [
        row.item
        for row in client.get(path, {"category": "people"}).context["recommendations"]
    ] == [author.item]
    assert [
        row.item
        for row in client.get(path, {"category": "unexpected"}).context[
            "recommendations"
        ]
    ] == [podcast]
    evidence.expires_at = timezone.now() - timedelta(seconds=1)
    evidence.save(update_fields=["expires_at"])
    assert b"A provider suggestion" not in client.get(path).content
    evidence.expires_at = timezone.now() + timedelta(days=1)
    evidence.save(update_fields=["expires_at"])
    evidence.source.show_credit = False
    evidence.source.save(update_fields=["show_credit"])
    assert b"A provider suggestion" not in client.get(path).content


@pytest.mark.django_db
def test_lok_041_feed_links_are_bounded_and_repeat_import_is_safe(tmp_path):
    path = tmp_path / "feed.xml"
    path.write_text(
        '<rss version="2.0"><channel><item><title>Episode one</title>'
        "<link>https://example.org/one</link><description>Unimported text</description>"
        "</item></channel></rss>",
        encoding="utf-8",
    )
    options = {
        "subtype": "podcast",
        "feed_url": "https://example.org/feed.xml",
        "revision": "1",
        "rights": "Fixture citation",
        "rights_reviewed": True,
    }
    for _ in range(2):
        call_command("import_learning_feed", path, **options)
    item = CatalogueItem.objects.get(kind=ItemKind.LEARNING, subtype="podcast")
    assert (
        item.title == "Episode one"
        and item.learning_resource.resource_url == "https://example.org/one"
    )
    assert not item.learning_resource.summary
    assert feed_links(
        b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Entry</title>'
        b'<link href="https://example.org/entry"/></entry></feed>'
    ) == [("Entry", "https://example.org/entry")]
    with pytest.raises(ValidationError):
        feed_links(b'<!DOCTYPE rss><rss version="2.0"/>')
