from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.core.signing import BadSignature
from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import (
    require_http_methods,
    require_POST,
    require_safe,
)

from apps.catalogue.models import ItemKind
from apps.catalogue.services import public_redirect_target
from apps.integrations.adapters import MUSIC_ENDPOINTS, search_external
from apps.integrations.http import ProviderUnavailable

from .forms import (
    BookAnnotationForm,
    FoodAnnotationForm,
    ItemSettingsForm,
    LanguageEntryForm,
    LearningAnnotationForm,
    ManualItemForm,
    MovieAnnotationForm,
    MusicAnnotationForm,
    SearchForm,
    TVAnnotationForm,
)
from .models import (
    BookAnnotation,
    FoodAnnotation,
    LanguageEntry,
    LearningAnnotation,
    MovieAnnotation,
    MusicAnnotation,
    TVAnnotation,
    UserItem,
)
from .services import (
    EXTERNAL_KINDS,
    available_items,
    local_matches,
    save_item,
    save_manual_item,
    save_signed_candidate,
    sign_candidate,
)

ANNOTATION_FORMS = {
    ItemKind.LEARNING: (
        LearningAnnotation,
        LearningAnnotationForm,
        "learning",
        "Private learning links",
    ),
    ItemKind.BOOK: (
        BookAnnotation,
        BookAnnotationForm,
        "book",
        "Personal book details",
    ),
    ItemKind.BOOK_EDITION: (
        BookAnnotation,
        BookAnnotationForm,
        "book",
        "Personal book details",
    ),
    ItemKind.MOVIE: (
        MovieAnnotation,
        MovieAnnotationForm,
        "movie",
        "Personal film details",
    ),
    ItemKind.SHOW: (TVAnnotation, TVAnnotationForm, "tv", "Personal TV details"),
    ItemKind.CUISINE: (
        FoodAnnotation,
        FoodAnnotationForm,
        "food",
        "Private food details",
    ),
    ItemKind.DISH: (FoodAnnotation, FoodAnnotationForm, "food", "Private food details"),
    **{
        kind: (MusicAnnotation, MusicAnnotationForm, "music", "Personal music details")
        for kind in MUSIC_ENDPOINTS
    },
}


@never_cache
@login_required
@require_safe
def index(request):
    items = (
        UserItem.objects.filter(owner=request.user)
        .select_related("item")
        .order_by("item__title_key", "pk")
    )
    return render(
        request,
        "libraries/index.html",
        {
            "page_obj": Paginator(items, 24).get_page(request.GET.get("page")),
        },
    )


@never_cache
@login_required
@require_safe
def add(request):
    form = SearchForm(request.GET or None)
    context = {"form": form}
    if form.is_valid():
        kind = form.cleaned_data["kind"]
        query = form.cleaned_data["query"]
        context["matches"] = local_matches(request.user, query, kind)
        context["has_provider"] = kind in EXTERNAL_KINDS
        if request.GET.get("external") == "yes" and kind in EXTERNAL_KINDS:
            try:
                context["external_matches"] = [
                    (candidate, sign_candidate(request.user, candidate))
                    for candidate in search_external(kind, query)
                ]
            except ProviderUnavailable:
                context["provider_unavailable"] = True
    return render(request, "libraries/add.html", context)


@never_cache
@login_required
@require_POST
def save_existing(request, item_id):
    item = available_items(request.user).filter(
        public_id=item_id
    ).first() or public_redirect_target(item_id)
    if item is None:
        raise Http404
    try:
        saved = save_item(request.user, item)
    except ValidationError as error:
        messages.error(request, error.messages[0])
        return redirect("libraries:add")
    messages.success(request, "Saved to your library.")
    return redirect("libraries:edit", saved.public_id)


@never_cache
@login_required
@require_POST
def save_external(request):
    try:
        saved = save_signed_candidate(request.user, request.POST.get("candidate", ""))
    except (BadSignature, ValidationError):
        messages.error(
            request, "This result is unavailable. Search again or add it manually."
        )
        return redirect("libraries:add")
    messages.success(request, "Saved to your library.")
    return redirect("libraries:edit", saved.public_id)


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def manual(request):
    kind = request.GET.get("kind")
    form = ManualItemForm(
        request.POST if request.method == "POST" else None,
        initial={"kind": kind} if kind in ItemKind.values else None,
    )
    if form.is_valid():
        saved = save_manual_item(request.user, **form.cleaned_data)
        messages.success(request, "Saved to your library.")
        return redirect("libraries:edit", saved.public_id)
    return render(request, "libraries/manual.html", {"form": form})


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def edit(request, saved_id):
    rows = UserItem.objects.select_related("item")
    if request.method == "POST":
        rows = rows.select_for_update(of=("self",))
    saved = get_object_or_404(rows, owner=request.user, public_id=saved_id)
    data = request.POST if request.method == "POST" else None
    form = ItemSettingsForm(data, instance=saved)
    annotation_form = None
    heading = ""
    config = ANNOTATION_FORMS.get(saved.item.kind)
    if saved.item.kind == ItemKind.PLACE and saved.item.subtype == "restaurant":
        config = ANNOTATION_FORMS[ItemKind.DISH]
    if config:
        model, factory, prefix, heading = config
        annotation = model.objects.filter(saved_item=saved).first() or model(
            saved_item=saved
        )
        annotation_form = factory(data, prefix=prefix, instance=annotation)
    if form.is_valid() and (annotation_form is None or annotation_form.is_valid()):
        form.save()
        if annotation_form is not None and annotation_form.has_changed():
            annotation_form.save()
        messages.success(request, "Saved item updated.")
        return redirect("libraries:edit", saved.public_id)
    return render(
        request,
        "libraries/edit.html",
        {
            "saved": saved,
            "form": form,
            "annotation_form": annotation_form,
            "annotation_heading": heading,
        },
    )


@never_cache
@login_required
@require_POST
def remove(request, saved_id):
    saved = get_object_or_404(UserItem, owner=request.user, public_id=saved_id)
    saved.delete()
    messages.success(request, "Removed from your library.")
    return redirect("libraries:index")


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def language_entries(request, saved_id):
    saved_items = UserItem.objects.select_related("item").filter(
        owner=request.user, item__kind=ItemKind.LANGUAGE
    )
    if request.method == "POST":
        saved_items = saved_items.select_for_update(of=("self",))
    saved = get_object_or_404(saved_items, public_id=saved_id)
    form = LanguageEntryForm(request.POST if request.method == "POST" else None)
    if form.is_valid():
        data = form.cleaned_data
        saved.language_entries.get_or_create(
            kind=data["kind"],
            label=data["label"],
            url=data["url"],
            defaults={"note": data["note"]},
        )
        return redirect("libraries:language-entries", saved_id)
    entries = saved.language_entries.order_by("kind", "label", "pk")
    return render(
        request,
        "libraries/language_entries.html",
        {
            "saved": saved,
            "form": form,
            "page_obj": Paginator(entries, 24).get_page(request.GET.get("page")),
        },
    )


@never_cache
@login_required
@require_POST
def remove_language_entry(request, saved_id, entry_id):
    entry = get_object_or_404(
        LanguageEntry,
        public_id=entry_id,
        saved_item__public_id=saved_id,
        saved_item__owner=request.user,
    )
    entry.delete()
    return redirect("libraries:language-entries", saved_id)
