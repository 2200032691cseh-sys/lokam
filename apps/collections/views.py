from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe

from .forms import TravelCollectionForm
from .models import Collection, CollectionItem


@never_cache
@login_required
@require_safe
def travel(request):
    collections = Collection.objects.filter(owner=request.user).order_by("title", "pk")
    return render(request, "collections/travel.html", {"collections": collections})


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def edit_travel(request, collection_id=None):
    collections = Collection.objects.filter(owner=request.user)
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
