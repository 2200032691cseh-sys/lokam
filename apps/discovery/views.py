from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_safe

from apps.catalogue.models import ItemKind
from apps.catalogue.services import public_items
from apps.collections.services import related_collections, shared_collections

from .categories import CATEGORIES
from .services import recommend


@never_cache
@login_required
@require_safe
def discover(request):
    kind = request.GET.get("kind", "")
    if kind not in ItemKind.values:
        kind = ""
    category = request.GET.get("category", "")
    if category not in CATEGORIES:
        category = ""
    seed_ids = (
        request.user.saved_items.filter(item__in=public_items())
        .order_by("pk")
        .values("item_id")[:40]
    )
    collections = related_collections(request.user, seed_ids).exclude(
        owner=request.user
    )
    if category == "collections" and not collections.exists():
        collections = (
            shared_collections(request.user)
            .exclude(owner=request.user)
            .order_by("title", "pk")
        )
    return render(
        request,
        "discovery/discover.html",
        {
            "recommendations": recommend(request.user, kind=kind, category=category),
            "category": category,
            "categories": [(key, value[0]) for key, value in CATEGORIES.items()],
            "related_collections": collections[:8]
            if category in {"", "collections"}
            else (),
        },
    )
