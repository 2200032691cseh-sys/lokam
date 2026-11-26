from apps.core.policies import access_filter
from apps.media.models import AssetState

from .models import Memory


def visible_memories(profile, viewer):
    return Memory.objects.filter(
        access_filter(viewer, owner_field="owner_id"), owner_id=profile.user_id
    ).order_by("position", "pk")


def available_photos(container):
    return (
        container.photos.filter(
            asset__owner_id=container.owner_id, asset__state=AssetState.READY
        )
        .select_related("asset")
        .order_by("position", "pk")
    )
