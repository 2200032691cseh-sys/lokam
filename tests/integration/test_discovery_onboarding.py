import pytest
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.urls import reverse

from apps.accounts.middleware import SESSION_GENERATION_KEY
from apps.catalogue.models import (
    CatalogueItem,
    ItemKind,
    ItemTag,
    SourceProvider,
    VocabularyTerm,
)
from apps.catalogue.services import record_source
from apps.discovery.models import ExplicitPreference
from apps.libraries.services import save_item


@pytest.mark.django_db
def test_lok_046_optional_onboarding_theme_scope_and_rediscovery(client):
    user_model = get_user_model()
    member = user_model.objects.create_user(
        username="member", email="member@example.test", email_verified=True
    )
    outsider = user_model.objects.create_user(
        username="outsider", email="outsider@example.test", email_verified=True
    )
    starter = CatalogueItem.objects.create(
        title="A public river film", kind=ItemKind.MOVIE, is_public=True
    )
    private = CatalogueItem.objects.create(
        owner=outsider, title="An outsider's notebook", kind=ItemKind.BOOK
    )
    owned = CatalogueItem.objects.create(
        owner=member, title="A private reading journal", kind=ItemKind.BOOK
    )
    theme = VocabularyTerm.objects.create(label="Rivers and lakes", kind="theme")
    hidden_theme = VocabularyTerm.objects.create(label="Hidden subject", kind="theme")
    ItemTag.objects.create(item=starter, term=theme)
    ItemTag.objects.create(item=private, term=hidden_theme)
    record_source(
        starter,
        provider=SourceProvider.MANUAL,
        reference="title",
        revision="1",
        url="https://example.test/film",
        fields={"title"},
        licence="Citation",
        show_credit=True,
    )

    def login(user):
        client.force_login(user)
        session = client.session
        session[SESSION_GENERATION_KEY] = user.session_generation
        session.save()

    discover = reverse("discovery:discover")
    interests = reverse("discovery:interests")
    assert client.post(interests, {"themes": [theme.pk]}).status_code == 302
    assert not ExplicitPreference.objects.exists()
    login(member)
    skip = client.get(discover)
    assert list(skip.context["curated"]) == [starter]
    assert b"Customize your profile" in client.get(interests).content
    invalid = client.post(interests, {"themes": [hidden_theme.pk]})
    assert invalid.context["form"].errors
    assert not ExplicitPreference.objects.exists()
    for _ in range(2):
        assert client.post(interests, {"themes": [theme.pk]}).url == discover
    assert ExplicitPreference.objects.filter(user=member).count() == 1
    with pytest.raises(IntegrityError), transaction.atomic():
        ExplicitPreference.objects.create(user=member, subject=theme)

    response = client.get(discover)
    assert [(row.item, row.method) for row in response.context["recommendations"]] == [
        (starter, "selected-theme")
    ]
    assert not client.get(discover, {"kind": ItemKind.BOOK}).context["recommendations"]
    saved = save_item(member, owned)
    save_item(outsider, private)
    response = client.get(discover, {"group": "rediscovery"})
    assert [row.pk for row in response.context["rediscovery"]] == [saved.pk]
    assert b"An outsider" not in response.content

    login(outsider)
    assert not client.get(discover).context["recommendations"]
    assert (
        b"A private reading journal"
        not in client.get(discover, {"group": "rediscovery"}).content
    )
    login(member)
    assert client.post(interests, {}).url == discover
    assert not ExplicitPreference.objects.exists()
