from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from apps.catalogue.models import ItemKind
from apps.catalogue.services import public_items
from apps.collections.services import related_collections

from .services import recommend


@never_cache
@login_required
@require_safe
def discover(request):
    kind = request.GET.get("kind", "")
    if kind not in ItemKind.values:
        kind = ""
    seed_ids = (
        request.user.saved_items.filter(item__in=public_items())
        .order_by("pk")
        .values("item_id")[:40]
    )
    return render(
        request,
        "discovery/discover.html",
        {
            "recommendations": recommend(request.user, kind=kind),
            "kind": kind,
            "kinds": ItemKind.choices,
            "related_collections": related_collections(request.user, seed_ids).exclude(
                owner=request.user
            )[:8],
        },
    )
