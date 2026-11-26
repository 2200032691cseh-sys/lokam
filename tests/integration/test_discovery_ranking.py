from collections import Counter

import pytest
from django.contrib.auth import get_user_model

from apps.catalogue.models import (
    CatalogueAlias,
    CatalogueItem,
    ItemKind,
    ItemPersonRole,
    ItemTag,
    Person,
    SourceProvider,
    VocabularyTerm,
)
from apps.catalogue.services import record_source
from apps.discovery.services import recommend
from apps.libraries.models import UserItem


@pytest.mark.django_db
def test_lok_044_mixed_ranking_caps_and_canonical_identity():
    owner = get_user_model().objects.create_user(
        email="ranking@example.test", username="ranking"
    )
    outsider = get_user_model().objects.create_user(
        email="outsider@example.test", username="outsider"
    )

    def public(title, kind):
        return CatalogueItem.objects.create(title=title, kind=kind, is_public=True)

    seed = public("Tagged seed", ItemKind.BOOK)
    UserItem.objects.create(owner=owner, item=seed, favourite=True)
    subject = VocabularyTerm.objects.create(kind="theme", label="Shared subject")
    extra = VocabularyTerm.objects.create(kind="genre", label="Repeated evidence")
    author = Person.objects.create(item=public("Credited author", ItemKind.PERSON))
    books = [public(f"Book {number:02}", ItemKind.BOOK) for number in range(12)]
    film = public("Also a film", ItemKind.MOVIE)
    novel_kind = public("New location", ItemKind.PLACE)
    for item in (seed, film, *books):
        ItemTag.objects.create(item=item, term=subject)
    for item in (seed, books[-1]):
        ItemTag.objects.create(item=item, term=extra)
    for item in books[:5]:
        ItemPersonRole.objects.create(item=item, person=author, role="author")
    CatalogueAlias.objects.create(item=books[0], title="Other title")
    record_source(
        novel_kind,
        provider=SourceProvider.MANUAL,
        reference="title",
        revision="1",
        url="https://example.test/place",
        fields={"title"},
        licence="Citation",
        show_credit=True,
    )

    rows = recommend(owner)
    assert rows == recommend(owner)
    assert recommend(outsider) == []
    assert Counter(row.item.kind for row in rows) == {
        ItemKind.BOOK: 8,
        ItemKind.MOVIE: 1,
        ItemKind.PLACE: 1,
    }
    assert [row.item for row in rows if row.item in books[:5]] == books[:3]
    assert rows[-1].item == novel_kind and rows[-1].method == "exploration"
    assert len({row.item.pk for row in rows}) == len(rows)
    typed = recommend(owner, kind=ItemKind.BOOK)
    assert len(typed) == 10
    assert len({row.score for row in typed}) == 1
