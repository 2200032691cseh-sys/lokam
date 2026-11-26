from django.db.models import Q

from apps.catalogue.relationships import supported_public_edges
from apps.core.policies import viewer_owns
from apps.libraries.services import profile_saves, visible_origin_items
from apps.media.models import AssetState


def visible_avatar(profile, viewer):
    avatar = profile.avatar
    if (
        avatar is not None
        and avatar.owner_id == profile.user_id
        and avatar.state == AssetState.READY
        and (profile.share_avatar or viewer_owns(viewer, profile.user_id))
    ):
        return avatar
    return None


def home_favourites(profile, viewer):
    return (
        profile_saves(profile, viewer)
        .select_related("item")
        .filter(
            visible_origin_items(profile, viewer),
            favourite=True,
            feature_on_home=True,
        )
        .order_by("item__title_key", "pk")[:8]
    )


def home_features(profile, viewer):
    favourites = list(home_favourites(profile, viewer))
    featured_ids = {saved.item_id for saved in favourites}
    edges = (
        supported_public_edges()
        .filter(Q(subject_id__in=featured_ids) | Q(object_id__in=featured_ids))
        .select_related("subject", "object")
        .order_by("id")[:16]
    )
    connections = [edge for edge in edges if edge.subject.kind != edge.object.kind][:6]
    return {
        "avatar": visible_avatar(profile, viewer),
        "featured_favourites": favourites,
        "connections": connections,
    }
