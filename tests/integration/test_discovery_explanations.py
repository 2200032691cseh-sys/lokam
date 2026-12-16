import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from apps.accounts.middleware import SESSION_GENERATION_KEY
from apps.catalogue.models import CatalogueItem, ItemKind, Predicate, SourceProvider
from apps.catalogue.relationships import record_edge, verify_edge
from apps.catalogue.services import record_source
from apps.libraries.services import save_item


@pytest.mark.django_db
def test_lok_045_discover_explains_each_reviewed_hop_and_withdrawal(client):
    member = get_user_model().objects.create_user(
        username="reader", email="reader@example.test", email_verified=True
    )
    book = CatalogueItem.objects.create(
        title="Novel on the lake", kind=ItemKind.BOOK, is_public=True
    )
    film = CatalogueItem.objects.create(
        title="Film on the lake", kind=ItemKind.MOVIE, is_public=True
    )
    lake = CatalogueItem.objects.create(
        title="The lake", kind=ItemKind.PLACE, is_public=True
    )

    def review(subject, predicate, target, reference):
        source = record_source(
            subject,
            provider=SourceProvider.MANUAL,
            reference=reference,
            revision="1",
            url=f"https://example.test/{reference}",
            fields={"relationship"},
            licence="Citation",
            show_credit=True,
        )
        edge = record_edge(
            subject, predicate, target, source=source, statement_id=reference
        )
        verify_edge(edge.pk)
        return source

    adaptation = review(film, Predicate.ADAPTED_FROM, book, "adaptation")
    review(film, Predicate.SET_IN, lake, "setting")
    save_item(member, book)
    url = reverse("discovery:discover")
    assert client.get(url).status_code == 302
    client.force_login(member)
    session = client.session
    session[SESSION_GENERATION_KEY] = member.session_generation
    session.save()

    response = client.get(url)
    results = {row.item: row for row in response.context["recommendations"]}
    assert results[film].reason == "Adaptation of Novel on the lake"
    assert [
        (citation.subject, citation.predicate, citation.target)
        for citation in results[lake].citations
    ] == [
        (film.title, "Adapted from", book.title),
        (film.title, "Set in", lake.title),
    ]
    assert b'href="https://example.test/adaptation"' in response.content
    assert b'href="https://example.test/setting"' in response.content

    adaptation.fields = ["title"]
    adaptation.save(update_fields=["fields"])
    response = client.get(url)
    assert response.context["recommendations"] == []
    assert b"https://example.test/adaptation" not in response.content
    assert b"https://example.test/setting" not in response.content
