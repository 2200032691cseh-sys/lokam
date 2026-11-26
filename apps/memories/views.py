from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import AnonymousUser
from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe

from apps.core.policies import viewer_owns
from apps.libraries.services import available_items
from apps.media.models import AssetState, MediaAsset
from apps.media.views import image_response
from apps.profiles.models import PageKey
from apps.profiles.services import visible_pages, visible_profiles

from .forms import AlbumForm, AlbumPhotoForm, MemoryForm, MemoryPhotoForm
from .models import Album, Memory
from .services import available_photos, visible_memories

EDITORS = {
    "album": (Album, AlbumForm, AlbumPhotoForm, "memories:album-edit"),
    "memory": (Memory, MemoryForm, MemoryPhotoForm, "memories:memory-edit"),
}


@never_cache
@login_required
@require_safe
def workspace(request):
    return render(
        request,
        "memories/workspace.html",
        {
            "albums": Album.objects.filter(owner=request.user).order_by(
                "position", "pk"
            ),
            "memories": Memory.objects.filter(owner=request.user).order_by(
                "position", "pk"
            ),
        },
    )


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def edit_record(request, mode, public_id=None):
    model, form_class, _, route = EDITORS[mode]
    rows = model.objects.filter(owner=request.user)
    data = request.POST if request.method == "POST" else None
    if data is not None:
        rows = rows.select_for_update()
    record = (
        get_object_or_404(rows, public_id=public_id)
        if public_id
        else model(owner=request.user)
    )
    if public_id and data is not None and data.get("action") == "delete":
        record.delete()
        return redirect("memories:workspace")
    options = {"owner": request.user} if mode == "memory" else {}
    form = form_class(data, instance=record, **options)
    if form.is_valid():
        form.save()
        return redirect(route, record.public_id)
    photos = available_photos(record) if record.pk else ()
    return render(
        request,
        "memories/edit.html",
        {"form": form, "record": record, "mode": mode, "photos": photos},
    )


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def edit_photo(request, mode, public_id, photo_id=None):
    model, _, form_class, route = EDITORS[mode]
    data = request.POST if request.method == "POST" else None
    rows = model.objects.filter(owner=request.user)
    if data is not None:
        rows = rows.select_for_update()
    record = get_object_or_404(rows, public_id=public_id)
    photos = record.photos.filter(asset__owner=request.user)
    if photo_id:
        photo = get_object_or_404(photos, public_id=photo_id)
    else:
        photo = record.photos.model(**{mode: record})
    if photo_id and data is not None and data.get("action") == "delete":
        photo.delete()
        return redirect(route, public_id)
    form = form_class(data, owner=request.user, instance=photo)
    if form.is_valid():
        asset = (
            MediaAsset.objects.select_for_update()
            .filter(
                pk=form.cleaned_data["asset"].pk,
                owner=request.user,
                state=AssetState.READY,
            )
            .first()
        )
        if asset is None:
            form.add_error("asset", "Choose an available photo.")
        elif photos.filter(asset=asset).exclude(pk=photo.pk).exists():
            form.add_error("asset", "This photo is already attached.")
        else:
            form.save()
            return redirect(route, public_id)
    return render(
        request,
        "memories/edit_photo.html",
        {
            "form": form,
            "record": record,
            "mode": mode,
            "photo": photo,
            "back_route": route,
        },
    )


def _visible_memory(request, username, memory_id):
    viewer = request.user
    if (
        request.GET.get("preview") == "public"
        and viewer.is_authenticated
        and viewer.username == username
    ):
        viewer = AnonymousUser()
    profile = get_object_or_404(visible_profiles(viewer), user__username=username)
    get_object_or_404(
        visible_pages(profile, viewer, include_disabled_for_owner=True),
        key=PageKey.MEMORIES,
    )
    memory = get_object_or_404(visible_memories(profile, viewer), public_id=memory_id)
    return memory, viewer_owns(viewer, memory.owner_id)


@never_cache
@require_safe
def detail(request, username, memory_id):
    memory, owner = _visible_memory(request, username, memory_id)
    interests = (
        memory.interests.filter(
            owner_id=memory.owner_id, item__in=available_items(request.user)
        )
        .select_related("item")
        .order_by("item__title_key", "pk")
        if owner
        else ()
    )
    return render(
        request,
        "memories/detail.html",
        {
            "memory": memory,
            "owner": owner,
            "username": username,
            "interests": interests,
            "photos": available_photos(memory) if owner or memory.share_photos else (),
            "preview": request.GET.get("preview") == "public",
        },
    )


@never_cache
@require_safe
def public_photo(request, username, memory_id, photo_id, variant):
    memory, owner = _visible_memory(request, username, memory_id)
    if not owner and not memory.share_photos:
        raise Http404
    photo = get_object_or_404(available_photos(memory), public_id=photo_id)
    return image_response(
        photo.asset, variant, download=owner and request.GET.get("download") == "1"
    )
