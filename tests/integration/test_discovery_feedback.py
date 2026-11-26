import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from apps.accounts.middleware import SESSION_GENERATION_KEY
from apps.catalogue.models import CatalogueItem, ItemKind, ItemTag, VocabularyTerm
from apps.discovery.models import RecommendationFeedback
from apps.libraries.services import save_item


@pytest.mark.django_db
def test_lok_047_feedback_owner_scope_and_reset_replay(client):
    members = get_user_model()
    owner = members.objects.create_user(
        username="owner", email="owner@example.test", email_verified=True
    )
    other = members.objects.create_user(
        username="other", email="other@example.test", email_verified=True
    )
    seed, candidate = [
        CatalogueItem.objects.create(title=title, kind=ItemKind.BOOK, is_public=True)
        for title in ("Seed book", "Candidate book")
    ]
    theme = VocabularyTerm.objects.create(kind="theme", label="Shared theme")
    for item in (seed, candidate):
        ItemTag.objects.create(item=item, term=theme)
    save_item(owner, seed)

    def login(user):
        client.force_login(user)
        session = client.session
        session[SESSION_GENERATION_KEY] = user.session_generation
        session.save()

    discover = reverse("discovery:discover")
    feedback = reverse("discovery:feedback")
    reset = reverse("discovery:reset")
    login(owner)
    card, token = client.get(discover).context["recommendation_cards"][0]
    assert card.item == candidate
    login(other)
    client.post(feedback, {"token": token, "action": "dismiss"})
    assert not RecommendationFeedback.objects.exists()
    login(owner)
    for _ in range(2):
        assert (
            client.post(feedback, {"token": token, "action": "uninterested"}).url
            == discover
        )
    assert RecommendationFeedback.objects.count() == 1
    assert client.get(discover).context["recommendations"][0].score < card.score
    client.post(feedback, {"token": token, "action": "dismiss"})
    assert client.get(discover).context["recommendations"] == []
    for _ in range(2):
        client.post(reset, {"generation": 0, "mode": "fresh"})
    assert owner.saved_items.count() == 1
    assert client.get(discover).context["recommendations"] == []
    client.post(feedback, {"token": token, "action": "dismiss"})
    assert not RecommendationFeedback.objects.exists()
    client.post(reset, {"generation": 1, "mode": "rebuild"})
    assert client.get(discover).context["recommendations"][0].item == candidate
