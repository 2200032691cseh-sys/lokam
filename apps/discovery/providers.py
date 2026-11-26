from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from apps.catalogue.identifiers import Namespace
from apps.catalogue.models import CatalogueItem, ItemKind, SourceProvider
from apps.catalogue.services import public_items

from .models import ProviderSuggestion

TMDB_NAMESPACES = {
    ItemKind.MOVIE: Namespace.TMDB_MOVIE,
    ItemKind.SHOW: Namespace.TMDB_SHOW,
}


@transaction.atomic
def record_provider_suggestion(seed, target, *, source, expires_at):
    now = timezone.now()
    namespace = TMDB_NAMESPACES.get(seed.kind)
    locked = (
        CatalogueItem.objects.select_for_update()
        .filter(pk__in=(seed.pk, target.pk))
        .order_by("pk")
    )
    if (
        len(list(locked)) != 2
        or public_items().filter(pk__in=(seed.pk, target.pk)).count() != 2
        or source.item_id != seed.pk
        or source.provider != SourceProvider.TMDB
        or namespace is None
        or target.kind != seed.kind
        or not seed.external_ids.filter(namespace=namespace).exists()
        or not target.external_ids.filter(namespace=namespace).exists()
        or not source.show_credit
        or "suggestion" not in source.fields
        or timezone.is_naive(expires_at)
        or not now < expires_at <= now + timedelta(days=30)
    ):
        raise ValidationError(
            "Suggestions need two public items, brief expiry and permitted provider evidence."
        )
    return ProviderSuggestion.objects.update_or_create(
        seed=seed, target=target, source=source, defaults={"expires_at": expires_at}
    )[0]


def eligible_provider_suggestions():
    if not settings.LOKAM_TMDB_SUGGESTIONS_ENABLED:
        return ProviderSuggestion.objects.none()
    public = public_items()
    return ProviderSuggestion.objects.filter(
        seed__in=public,
        target__in=public,
        expires_at__gt=timezone.now(),
        source__item_id=F("seed_id"),
        source__show_credit=True,
        source__fields__contains=["suggestion"],
        source__provider=SourceProvider.TMDB,
        seed__kind__in=TMDB_NAMESPACES,
        target__kind=F("seed__kind"),
    )
