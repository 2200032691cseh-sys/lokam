from django.contrib.auth import get_user_model
from django.core import signing
from django.db import transaction

from apps.catalogue.services import public_items

from .models import DiscoveryConfiguration, RecommendationFeedback
from .preferences import theme_preferences

SALT = "discovery.feedback"


def configuration(user):
    return DiscoveryConfiguration.objects.filter(
        user=user
    ).first() or DiscoveryConfiguration(user=user)


def feedback_token(user, generation, candidate):
    return signing.dumps([user.pk, generation, candidate], salt=SALT)


@transaction.atomic
def submit_feedback(user, token, action):
    if action not in RecommendationFeedback.Action.values:
        return False
    try:
        member_id, generation, candidate = signing.loads(token, salt=SALT, max_age=3600)
    except signing.BadSignature:
        return False
    get_user_model().objects.select_for_update().get(pk=user.pk)
    if (
        member_id != user.pk
        or generation != configuration(user).generation
        or not public_items().filter(pk=candidate).exists()
    ):
        return False
    row, _ = RecommendationFeedback.objects.get_or_create(
        user=user, candidate_id=candidate, defaults={"action": action}
    )
    if action == RecommendationFeedback.Action.DISMISS and row.action != action:
        row.action = action
        row.save(update_fields=["action"])
    return True


@transaction.atomic
def reset_discovery(user, generation, *, rebuild):
    get_user_model().objects.select_for_update().get(pk=user.pk)
    config = configuration(user)
    if config.generation != generation:
        return False
    theme_preferences(user).delete()
    RecommendationFeedback.objects.filter(user=user).delete()
    config.generation += 1
    config.saved_cutoff = (
        0
        if rebuild
        else (
            user.saved_items.order_by("-pk").values_list("pk", flat=True).first() or 0
        )
    )
    config.save()
    return True
