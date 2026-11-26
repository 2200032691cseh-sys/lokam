from django.db.models import Q

from apps.catalogue.services import public_items
from apps.core.policies import Visibility
from apps.libraries.services import available_items
from apps.media.models import AssetState
from apps.profiles.models import PageKey, ProfilePage
from apps.profiles.services import visible_profiles

from .models import Collection


def shared_collections(viewer):
    pages = ProfilePage.objects.filter(
        profile__in=visible_profiles(viewer),
        key=PageKey.COLLECTIONS,
        enabled=True,
        visibility=Visibility.PUBLIC,
    ).values("profile__user_id")
    return Collection.objects.filter(
        scope=Collection.Scope.GENERAL,
        visibility=Visibility.PUBLIC,
        owner_id__in=pages,
    )


def visible_collections(viewer):
    shared = Q(pk__in=shared_collections(viewer).values("pk"))
    if viewer.is_authenticated:
        shared |= Q(owner=viewer)
    return Collection.objects.filter(shared, scope=Collection.Scope.GENERAL).order_by(
        "title", "pk"
    )


def visible_entries(collection, viewer):
    allowed = Q(catalogue_item__in=public_items())
    if viewer.is_authenticated and viewer.pk == collection.owner_id:
        allowed |= Q(
            saved_item__owner=viewer, saved_item__item__in=available_items(viewer)
        )
    return (
        collection.entries.filter(allowed)
        .select_related("saved_item__item", "catalogue_item")
        .order_by("position", "pk")
    )


def visible_cover(collection, viewer):
    cover = collection.cover
    if (
        cover is not None
        and cover.owner_id == collection.owner_id
        and cover.state == AssetState.READY
        and (
            collection.share_cover
            or (viewer.is_authenticated and viewer.pk == collection.owner_id)
        )
    ):
        return cover
    return None


def related_collections(viewer, item_ids):
    return (
        shared_collections(viewer)
        .filter(
            entries__catalogue_item_id__in=item_ids,
            entries__catalogue_item__in=public_items(),
        )
        .select_related("owner")
        .order_by("title", "pk")
        .distinct()
    )
