from concurrent.futures import ThreadPoolExecutor
from io import StringIO
from threading import Barrier

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connections
from django.urls import reverse

from apps.accounts.middleware import SESSION_GENERATION_KEY
from apps.catalogue.identifiers import Namespace
from apps.catalogue.merges import merge_public_items
from apps.catalogue.models import (
    Book,
    BookEdition,
    CatalogueItem,
    CatalogueMergeAudit,
    CatalogueRelationship,
    ItemKind,
    Predicate,
    SourceProvider,
)
from apps.catalogue.relationships import record_edge, verify_edge
from apps.catalogue.services import bind_identifier, record_source, resolve_exact
from apps.collections.models import Collection, CollectionItem
from apps.jobs.services import enqueue
from apps.libraries.models import BookAnnotation, UserItem
from apps.timeline.models import TimelineChapter, TimelineItem


def catalogue(kind, title):
    return CatalogueItem.objects.create(kind=kind, title=title, is_public=True)


@pytest.mark.django_db
def test_lok_039_dry_run_and_merge_keep_references_and_reviewed_evidence(client):
    staff = get_user_model().objects.create_user(
        username="reviewer",
        email="reviewer@example.test",
        is_staff=True,
    )
    owner = get_user_model().objects.create_user(
        username="reader",
        email="reader@example.test",
        email_verified=True,
    )
    source = catalogue(ItemKind.BOOK, "Original title")
    target = catalogue(ItemKind.BOOK, "Reviewed title")
    bind_identifier(source, Namespace.OPEN_LIBRARY_WORK, "OL555W")
    bind_identifier(target, Namespace.WIKIDATA, "Q556")
    old_book, new_book = (
        Book.objects.create(item=source),
        Book.objects.create(item=target),
    )
    edition = BookEdition.objects.create(
        item=catalogue(ItemKind.BOOK_EDITION, "A book edition"), book=old_book
    )
    citation = record_source(
        source,
        provider=SourceProvider.MANUAL,
        reference="title",
        revision="1",
        url="https://example.org/book",
        fields={"title"},
        licence="Citation only",
        show_credit=True,
    )
    saved = UserItem.objects.create(owner=owner, item=source, note="Private note")
    annotation = BookAnnotation.objects.create(
        saved_item=saved, personal_significance="Keep this annotation"
    )
    chapter = TimelineChapter.objects.create(owner=owner, title="A chapter")
    timeline_item = TimelineItem.objects.create(chapter=chapter, saved_item=saved)
    collection = Collection.objects.create(
        owner=owner, title="Books", scope=Collection.Scope.GENERAL
    )
    collection_item = CollectionItem.objects.create(
        collection=collection, catalogue_item=source, position=0
    )
    film = catalogue(ItemKind.MOVIE, "An adaptation")
    assertion = record_source(
        film,
        provider=SourceProvider.MANUAL,
        reference="adaptation",
        revision="1",
        url="https://example.org/film",
        fields={"relationship"},
        licence="Citation only",
        show_credit=True,
    )
    old_edge = record_edge(
        film, Predicate.ADAPTED_FROM, source, source=assertion, statement_id="first"
    )
    remaining_edge = record_edge(
        film, Predicate.ADAPTED_FROM, target, source=assertion, statement_id="second"
    )
    verify_edge(old_edge.pk)
    pending = enqueue("enrich-book", source.pk, f"enrich-book:{source.pk}")
    output = StringIO()
    call_command(
        "merge_catalogue_items",
        source.public_id,
        target.public_id,
        operator=staff.username,
        stdout=output,
    )
    assert "Dry run passed" in output.getvalue()
    source.refresh_from_db()
    assert source.merged_into_id is None and not CatalogueMergeAudit.objects.exists()
    with pytest.raises(CommandError):
        call_command(
            "merge_catalogue_items",
            source.public_id,
            target.public_id,
            operator=staff.username,
            apply=True,
        )
    for _ in range(2):
        call_command(
            "merge_catalogue_items",
            source.public_id,
            target.public_id,
            operator=staff.username,
            apply=True,
            reviewed=True,
        )
    source.refresh_from_db()
    assert source.merged_into == target and CatalogueMergeAudit.objects.count() == 1
    assert (
        resolve_exact(
            [(Namespace.OPEN_LIBRARY_WORK, "OL555W"), (Namespace.WIKIDATA, "Q556")]
        )
        == target
    )
    for related in (saved, collection_item, pending, citation, remaining_edge, edition):
        related.refresh_from_db()
    assert saved.item == target and saved.note == "Private note"
    assert BookAnnotation.objects.get(pk=annotation.pk).saved_item == saved
    assert TimelineItem.objects.get(pk=timeline_item.pk).saved_item == saved
    assert collection_item.catalogue_item == target and edition.book == new_book
    assert citation.item == target and pending.object_id == target.pk
    assert (
        remaining_edge.verified_at is not None and remaining_edge.evidence.count() == 2
    )
    assert CatalogueRelationship.objects.filter(subject=film).count() == 1
    path = reverse("catalogue:detail", args=[source.public_id])
    response = client.get(path)
    assert response.status_code == 301 and response.url == reverse(
        "catalogue:detail", args=[target.public_id]
    )
    assert b"Original title" in client.get(response.url).content
    client.force_login(owner)
    session = client.session
    session[SESSION_GENERATION_KEY] = owner.session_generation
    session.save()
    assert (
        client.post(
            reverse("libraries:save-existing", args=[source.public_id])
        ).status_code
        == 302
    )
    assert UserItem.objects.filter(owner=owner).count() == 1
    target.is_public = False
    target.save(update_fields=["is_public"])
    assert client.get(path).status_code == 404


@pytest.mark.django_db
def test_lok_039_secondary_matches_and_collisions_do_not_merge():
    staff = get_user_model().objects.create_user(
        username="reviewer",
        email="reviewer@example.test",
        is_staff=True,
    )
    owner = get_user_model().objects.create_user(
        username="reader", email="reader@example.test"
    )
    source = catalogue(ItemKind.BOOK, "Same title")
    target = catalogue(ItemKind.BOOK, "Same title")
    bind_identifier(source, Namespace.WIKIDATA, "Q440")
    bind_identifier(target, Namespace.WIKIDATA, "Q441")
    output = StringIO()
    call_command("review_catalogue_duplicates", source.public_id, stdout=output)
    assert str(target.public_id) in output.getvalue()
    with pytest.raises(CommandError, match="Conflicting identifiers"):
        call_command(
            "merge_catalogue_items",
            source.public_id,
            target.public_id,
            operator=staff.username,
            apply=True,
            reviewed=True,
        )
    target.external_ids.all().delete()
    left = UserItem.objects.create(owner=owner, item=source, note="Left note")
    right = UserItem.objects.create(owner=owner, item=target, note="Right note")
    with pytest.raises(CommandError, match="metadata requires review"):
        call_command(
            "merge_catalogue_items",
            source.public_id,
            target.public_id,
            operator=staff.username,
            apply=True,
            reviewed=True,
        )
    assert UserItem.objects.get(pk=left.pk).note == "Left note"
    assert UserItem.objects.get(pk=right.pk).note == "Right note"
    assert resolve_exact([(Namespace.WIKIDATA, "Q440")]) == source
    assert not CatalogueMergeAudit.objects.exists()


@pytest.mark.django_db(transaction=True)
def test_lok_039_concurrent_retries_keep_one_redirect_and_audit():
    staff = get_user_model().objects.create_user(
        username="reviewer", email="reviewer@example.test", is_staff=True
    )
    source = catalogue(ItemKind.PLACE, "Source destination")
    target = catalogue(ItemKind.PLACE, "Canonical destination")
    rendezvous = Barrier(2)

    def merge():
        try:
            rendezvous.wait(timeout=5)
            return merge_public_items(
                source.public_id, target.public_id, operator=staff, apply=True
            ).pk
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        first, second = pool.submit(merge), pool.submit(merge)
        assert first.result(timeout=10) == second.result(timeout=10) == target.pk
    assert CatalogueMergeAudit.objects.filter(source=source, target=target).count() == 1
    source.refresh_from_db()
    assert source.merged_into_id == target.pk
