from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import AnonymousUser
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Max
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import (
    require_http_methods,
    require_POST,
    require_safe,
)

from apps.catalogue.services import public_items
from apps.media.views import image_response

from .forms import (
    CatalogueSearchForm,
    CollectionEntryForm,
    CollectionForm,
    TravelCollectionForm,
)
from .models import Bookmark, Collection, CollectionItem
from .services import (
    related_collections,
    shared_collections,
    visible_collections,
    visible_cover,
    visible_entries,
)


@never_cache
@login_required
@require_safe
def index(request):
    collections = visible_collections(request.user).filter(owner=request.user)
    bookmarks = (
        shared_collections(request.user)
        .filter(bookmarks__owner=request.user)
        .select_related("owner")
        .order_by("title", "pk")
    )
    return render(
        request,
        "collections/index.html",
        {"collections": collections, "bookmarks": bookmarks},
    )


def _owned_general(owner):
    return Collection.objects.filter(owner=owner, scope=Collection.Scope.GENERAL)


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def edit(request, collection_id=None):
    data = request.POST if request.method == "POST" else None
    rows = _owned_general(request.user)
    if data is not None:
        rows = rows.select_for_update()
    collection = (
        get_object_or_404(rows, public_id=collection_id)
        if collection_id
        else Collection(owner=request.user, scope=Collection.Scope.GENERAL)
    )
    if collection_id and data is not None and data.get("action") == "delete":
        collection.delete()
        return redirect("collections:index")
    form = CollectionForm(data, owner=request.user, instance=collection)
    if form.is_valid():
        form.save()
        return redirect("collections:edit", collection.public_id)
    return _edit_page(request, collection, form=form)


def _edit_page(request, collection, *, form=None, entry_form=None):
    if form is None:
        form = CollectionForm(owner=request.user, instance=collection)
    if entry_form is None:
        entry_form = CollectionEntryForm(owner=request.user)
    search_form = CatalogueSearchForm(request.GET or None)
    matches = ()
    if collection.pk and search_form.is_valid():
        matches = (
            public_items()
            .filter(title_key__contains=search_form.cleaned_data["query"])
            .order_by("title_key", "pk")[:24]
        )
    return render(
        request,
        "collections/edit.html",
        {
            "form": form,
            "collection": collection,
            "entry_form": entry_form,
            "search_form": search_form,
            "matches": matches,
            "entries": visible_entries(collection, request.user)
            if collection.pk
            else (),
        },
    )


@never_cache
@login_required
@require_POST
@transaction.atomic
def add_entry(request, collection_id):
    collection = get_object_or_404(
        _owned_general(request.user).select_for_update(), public_id=collection_id
    )
    form = CollectionEntryForm(request.POST, owner=request.user)
    if not form.is_valid():
        return _edit_page(request, collection, entry_form=form)
    position = (
        collection.entries.aggregate(last=Max("position", default=-1))["last"] + 1
    )
    collection.entries.get_or_create(
        saved_item=form.cleaned_data.get("saved_item"),
        catalogue_item=form.cleaned_data.get("catalogue_item"),
        defaults={"position": position},
    )
    return redirect("collections:edit", collection_id)


@never_cache
@login_required
@require_POST
@transaction.atomic
def change_entry(request, collection_id, entry_id):
    collection = get_object_or_404(
        _owned_general(request.user).select_for_update(), public_id=collection_id
    )
    entries = visible_entries(collection, request.user)
    entry = get_object_or_404(entries, pk=entry_id)
    action = request.POST.get("action")
    if action == "delete":
        entry.delete()
    elif action in {"up", "down"}:
        neighbor = (
            entries.filter(position__lt=entry.position).order_by("-position").first()
            if action == "up"
            else entries.filter(position__gt=entry.position).first()
        )
        if neighbor:
            original, destination = entry.position, neighbor.position
            entry.position = (
                collection.entries.aggregate(last=Max("position"))["last"] + 1
            )
            entry.save(update_fields=["position"])
            neighbor.position = original
            neighbor.save(update_fields=["position"])
            entry.position = destination
            entry.save(update_fields=["position"])
    return redirect("collections:edit", collection_id)


def _public_view(request, collection_id):
    viewer = request.user
    rows = visible_collections(viewer).select_related("owner", "cover")
    collection = get_object_or_404(rows, public_id=collection_id)
    preview = (
        viewer.is_authenticated
        and viewer.pk == collection.owner_id
        and request.GET.get("preview") == "public"
    )
    if preview:
        viewer = AnonymousUser()
        collection = get_object_or_404(
            shared_collections(viewer).select_related("owner", "cover"),
            public_id=collection_id,
        )
    return collection, viewer, preview


@never_cache
@require_safe
def detail(request, collection_id):
    collection, viewer, preview = _public_view(request, collection_id)
    entries = visible_entries(collection, viewer)
    canonical_ids = (
        entries.exclude(catalogue_item__isnull=True)
        .order_by()
        .values("catalogue_item_id")
    )
    return render(
        request,
        "collections/detail.html",
        {
            "collection": collection,
            "preview": preview,
            "public_link": request.build_absolute_uri(request.path)
            if shared_collections(AnonymousUser()).filter(pk=collection.pk).exists()
            else "",
            "owner": viewer.is_authenticated and viewer.pk == collection.owner_id,
            "can_bookmark": viewer.is_authenticated
            and viewer.pk != collection.owner_id,
            "bookmarked": viewer.is_authenticated
            and collection.bookmarks.filter(owner=viewer).exists(),
            "cover": visible_cover(collection, viewer),
            "page_obj": Paginator(entries, 24).get_page(request.GET.get("page")),
            "related": related_collections(viewer, canonical_ids).exclude(
                pk=collection.pk
            )[:8],
        },
    )


@never_cache
@require_safe
def cover(request, collection_id):
    collection, viewer, _ = _public_view(request, collection_id)
    asset = visible_cover(collection, viewer)
    if asset is None:
        raise Http404
    return image_response(asset, "small")


@never_cache
@login_required
@require_POST
@transaction.atomic
def bookmark(request, collection_id):
    if request.POST.get("action") == "remove":
        Bookmark.objects.filter(
            owner=request.user, collection__public_id=collection_id
        ).delete()
        return redirect("collections:index")
    collection = get_object_or_404(
        shared_collections(request.user).exclude(owner=request.user),
        public_id=collection_id,
    )
    Bookmark.objects.get_or_create(owner=request.user, collection=collection)
    return redirect("collections:detail", collection_id)


@never_cache
@login_required
@require_safe
def travel(request):
    collections = Collection.objects.filter(
        owner=request.user, scope=Collection.Scope.TRAVEL
    ).order_by("title", "pk")
    return render(request, "collections/travel.html", {"collections": collections})


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def edit_travel(request, collection_id=None):
    collections = Collection.objects.filter(
        owner=request.user, scope=Collection.Scope.TRAVEL
    )
    if request.method == "POST" and collection_id:
        collections = collections.select_for_update()
    collection = (
        get_object_or_404(collections, public_id=collection_id)
        if collection_id
        else Collection(owner=request.user)
    )
    if (
        request.method == "POST"
        and collection_id
        and request.POST.get("action") == "delete"
    ):
        collection.delete()
        return redirect("collections:travel")
    form = TravelCollectionForm(
        request.POST if request.method == "POST" else None,
        owner=request.user,
        instance=collection,
    )
    if form.is_valid():
        selected = list(
            form.cleaned_data["destinations"].select_for_update(of=("self",))
        )
        form.save()
        collection.entries.all().delete()
        CollectionItem.objects.bulk_create(
            CollectionItem(collection=collection, saved_item=saved, position=index)
            for index, saved in enumerate(selected)
        )
        return redirect("collections:travel-edit", collection.public_id)
    return render(
        request,
        "collections/travel_edit.html",
        {"form": form, "collection": collection},
    )
