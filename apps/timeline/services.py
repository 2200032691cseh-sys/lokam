from django.db.models import Q

from apps.core.policies import access_filter, viewer_owns
from apps.libraries.services import profile_saves, visible_origin_items
from apps.memories.services import visible_memories
from apps.profiles.models import PageKey
from apps.profiles.services import visible_pages

from .models import TimelineChapter


def visible_chapters(profile, viewer):
    return TimelineChapter.objects.filter(
        access_filter(viewer, owner_field="owner_id"), owner_id=profile.user_id
    ).order_by("position", "pk")


def visible_items(chapter, profile, viewer):
    owner = viewer_owns(viewer, profile.user_id)
    saved = profile_saves(profile, viewer)
    if not owner:
        saved = saved.filter(visible_origin_items(profile, viewer))
    eligible = Q(saved_item__in=saved) | Q(saved_item__isnull=True, memory__isnull=True)
    if (
        visible_pages(profile, viewer, include_disabled_for_owner=True)
        .filter(key=PageKey.MEMORIES)
        .exists()
    ):
        eligible |= Q(memory__in=visible_memories(profile, viewer))
    return (
        chapter.items.filter(
            access_filter(viewer, owner_field="chapter__owner_id"),
            eligible,
        )
        .select_related("saved_item__item", "memory")
        .order_by("position", "pk")
    )
