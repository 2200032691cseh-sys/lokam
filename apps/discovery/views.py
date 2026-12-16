from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import (
    require_http_methods,
    require_POST,
    require_safe,
)

from apps.catalogue.models import ItemKind
from apps.catalogue.services import public_items
from apps.collections.services import related_collections, shared_collections
from apps.libraries.services import available_items

from .categories import CATEGORIES
from .feedback import configuration, feedback_token, reset_discovery, submit_feedback
from .models import RecommendationFeedback
from .preferences import InterestForm, replace_themes, theme_preferences
from .services import recommend


class ResetForm(forms.Form):
    generation = forms.IntegerField(min_value=0, widget=forms.HiddenInput)
    mode = forms.ChoiceField(
        label="After resetting",
        choices=[("fresh", "Start fresh"), ("rebuild", "Use my saved items")],
    )


@never_cache
@login_required
@require_POST
def feedback(request):
    if not submit_feedback(
        request.user, request.POST.get("token", ""), request.POST.get("action", "")
    ):
        messages.error(
            request, "That recommendation has expired. Try again from Discover."
        )
    return redirect("discovery:discover")


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def reset(request):
    form = ResetForm(
        request.POST if request.method == "POST" else None,
        initial={"generation": configuration(request.user).generation},
    )
    if form.is_valid():
        if reset_discovery(
            request.user,
            form.cleaned_data["generation"],
            rebuild=form.cleaned_data["mode"] == "rebuild",
        ):
            messages.success(request, "Recommendations reset.")
        else:
            messages.info(request, "That reset form has expired.")
        return redirect("discovery:discover")
    response = render(request, "discovery/reset.html", {"form": form})
    response.headers["Referrer-Policy"] = "same-origin"
    return response


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def interests(request):
    selected = theme_preferences(request.user).values_list("subject_id", flat=True)
    form = InterestForm(
        request.POST if request.method == "POST" else None,
        selected=selected,
        initial={"themes": list(selected)},
    )
    if form.is_valid():
        try:
            replace_themes(request.user, form.cleaned_data["themes"])
        except ValidationError as exc:
            form.add_error("themes", exc)
        else:
            return redirect("discovery:discover")
    response = render(request, "discovery/interests.html", {"form": form})
    # Preserve the same-origin POST Origin header for browser CSRF checks.
    response.headers["Referrer-Policy"] = "same-origin"
    return response


@never_cache
@login_required
@require_safe
def discover(request):
    config = configuration(request.user)
    rediscover = request.GET.get("group") == "rediscovery"
    kind = request.GET.get("kind", "")
    if kind not in ItemKind.values:
        kind = ""
    category = request.GET.get("category", "")
    if category not in CATEGORIES:
        category = ""
    seed_ids = (
        request.user.saved_items.filter(
            item__in=public_items(), pk__gt=config.saved_cutoff
        )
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
    recommendations = (
        []
        if rediscover
        else recommend(request.user, kind=kind, category=category, config=config)
    )
    rediscovery = curated = ()
    saved = request.user.saved_items.filter(item__in=available_items(request.user))
    if kind:
        saved = saved.filter(item__kind=kind)
    if rediscover:
        rediscovery = list(
            saved.select_related("item").order_by(
                "-favourite", "item__title_key", "pk"
            )[:6]
        )
    elif not category and not recommendations and not saved.exists():
        starters = (
            public_items()
            .filter(sources__show_credit=True, sources__fields__contains=["title"])
            .exclude(
                pk__in=RecommendationFeedback.objects.filter(
                    user=request.user, action=RecommendationFeedback.Action.DISMISS
                ).values("candidate_id")
            )
        )
        if kind:
            starters = starters.filter(kind=kind)
        curated = starters.order_by("title_key", "pk").distinct()[:6]
    response = render(
        request,
        "discovery/discover.html",
        {
            "recommendations": recommendations,
            "recommendation_cards": [
                (row, feedback_token(request.user, config.generation, row.item.pk))
                for row in recommendations
            ],
            "rediscover": rediscover,
            "rediscovery": rediscovery,
            "curated": curated,
            "category": category,
            "kind": kind,
            "kinds": ItemKind.choices,
            "categories": [(key, value[0]) for key, value in CATEGORIES.items()],
            "related_collections": collections[:8]
            if not rediscover and category in {"", "collections"}
            else (),
        },
    )
    response.headers["Referrer-Policy"] = "same-origin"
    return response
