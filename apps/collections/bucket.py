from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe

from .forms import BucketListForm, CatalogueSearchForm
from .models import BucketListItem
from .services import bucket_targets


@never_cache
@login_required
@require_safe
def aspirations(request):
    rows = (
        BucketListItem.objects.filter(owner=request.user)
        .select_related("catalogue_item")
        .order_by("position", "pk")
    )
    return render(
        request,
        "collections/bucket_list.html",
        {
            "page_obj": Paginator(rows, 24).get_page(request.GET.get("page")),
        },
    )


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def edit_aspiration(request, public_id=None):
    data = request.POST if request.method == "POST" else None
    rows = BucketListItem.objects.filter(owner=request.user)
    if data is not None:
        rows = rows.select_for_update()
    aspiration = (
        get_object_or_404(rows, public_id=public_id)
        if public_id
        else BucketListItem(owner=request.user)
    )
    if public_id and data is not None and data.get("action") == "delete":
        aspiration.delete()
        return redirect("collections:bucket")
    form = BucketListForm(data, instance=aspiration)
    if form.is_valid():
        if aspiration.catalogue_item_id and not aspiration.pk:
            aspiration, _ = BucketListItem.objects.get_or_create(
                owner=request.user,
                catalogue_item=aspiration.catalogue_item,
                defaults={
                    "position": aspiration.position,
                    "fulfilled": aspiration.fulfilled,
                    "visibility": aspiration.visibility,
                },
            )
        else:
            aspiration = form.save()
        return redirect("collections:bucket-edit", aspiration.public_id)
    search = CatalogueSearchForm(request.GET or None)
    matches = ()
    if not aspiration.pk and search.is_valid():
        matches = (
            bucket_targets()
            .filter(title_key__contains=search.cleaned_data["query"])
            .order_by("title_key", "pk")[:24]
        )
    return render(
        request,
        "collections/bucket_edit.html",
        {
            "form": form,
            "aspiration": aspiration,
            "search": search,
            "matches": matches,
        },
    )
