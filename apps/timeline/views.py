from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import AnonymousUser
from django.core.paginator import Paginator
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe

from apps.core.policies import viewer_owns
from apps.profiles.models import PageKey, Profile
from apps.profiles.services import visible_pages, visible_profiles

from .forms import ChapterForm, TimelineItemForm
from .models import TimelineChapter, TimelineItem
from .services import visible_chapters, visible_items


@never_cache
@login_required
@require_safe
def index(request):
    rows = TimelineChapter.objects.filter(owner=request.user).order_by("position", "pk")
    return render(
        request,
        "timeline/index.html",
        {"page_obj": Paginator(rows, 24).get_page(request.GET.get("page"))},
    )


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def edit_chapter(request, chapter_id=None):
    data = request.POST if request.method == "POST" else None
    rows = TimelineChapter.objects.filter(owner=request.user)
    if data is not None:
        rows = rows.select_for_update()
    chapter = (
        get_object_or_404(rows, public_id=chapter_id)
        if chapter_id
        else TimelineChapter(owner=request.user)
    )
    if chapter_id and data is not None and data.get("action") == "delete":
        chapter.delete()
        return redirect("timeline:index")
    form = ChapterForm(data, instance=chapter)
    if form.is_valid():
        form.save()
        return redirect("timeline:chapter-edit", chapter.public_id)
    profile = Profile.objects.filter(user=request.user).first()
    entries = (
        visible_items(chapter, profile, request.user) if profile and chapter.pk else ()
    )
    return render(
        request,
        "timeline/edit.html",
        {"form": form, "chapter": chapter, "entries": entries},
    )


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
@transaction.atomic
def edit_item(request, chapter_id, item_id=None):
    data = request.POST if request.method == "POST" else None
    rows = TimelineChapter.objects.filter(owner=request.user)
    if data is not None:
        rows = rows.select_for_update()
    chapter = get_object_or_404(rows, public_id=chapter_id)
    profile = get_object_or_404(Profile, user=request.user)
    item = (
        get_object_or_404(
            visible_items(chapter, profile, request.user), public_id=item_id
        )
        if item_id
        else TimelineItem(chapter=chapter)
    )
    if item_id and data is not None and data.get("action") == "delete":
        item.delete()
        return redirect("timeline:chapter-edit", chapter_id)
    form = TimelineItemForm(data, instance=item, owner=request.user)
    if form.is_valid():
        form.save()
        return redirect("timeline:chapter-edit", chapter_id)
    return render(
        request,
        "timeline/item_edit.html",
        {"form": form, "chapter": chapter, "item": item},
    )


@never_cache
@require_safe
def chapter_detail(request, username, chapter_id):
    viewer = request.user
    preview = (
        request.GET.get("preview") == "public"
        and viewer.is_authenticated
        and viewer.username == username
    )
    if preview:
        viewer = AnonymousUser()
    profile = get_object_or_404(visible_profiles(viewer), user__username=username)
    get_object_or_404(
        visible_pages(profile, viewer, include_disabled_for_owner=True),
        key=PageKey.TIMELINE,
    )
    chapter = get_object_or_404(visible_chapters(profile, viewer), public_id=chapter_id)
    entries = visible_items(chapter, profile, viewer)
    return render(
        request,
        "timeline/chapter.html",
        {
            "chapter": chapter,
            "username": username,
            "preview": preview,
            "owner": viewer_owns(viewer, profile.user_id),
            "page_obj": Paginator(entries, 24).get_page(request.GET.get("page")),
        },
    )
