from datetime import timedelta

from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone

from apps.catalogue.services import public_items
from apps.collections.models import Bookmark, BucketListItem, Collection, CollectionItem
from apps.collections.services import shared_collections
from apps.core.policies import unblocked_filter
from apps.discovery.models import (
    DiscoveryConfiguration,
    ExplicitPreference,
    RecommendationFeedback,
)
from apps.jobs.services import active_lease, enqueue
from apps.libraries.models import (
    BookAnnotation,
    FoodAnnotation,
    LanguageEntry,
    LearningAnnotation,
    MovieAnnotation,
    MusicAnnotation,
    TVAnnotation,
    UserItem,
)
from apps.media.models import AssetState, MediaAsset
from apps.memories.models import Album, AlbumMedia, Memory, MemoryMedia
from apps.profiles.models import Profile, ProfilePage
from apps.social.models import Block, Follow, Notification
from apps.timeline.models import TimelineChapter, TimelineItem

from .models import ExportJob

ARTIFACT_LIFETIME = timedelta(hours=24)
ANNOTATION_FIELDS = {
    BookAnnotation: (
        "ownership",
        "personal_significance",
        "passage_citation",
    ),
    MovieAnnotation: ("favourite_scene", "favourite_performance"),
    MusicAnnotation: (
        "mood",
        "instruments",
        "languages",
        "musical_tradition",
        "personal_associations",
    ),
    TVAnnotation: ("favourite_relationships",),
    FoodAnnotation: ("ingredients", "flavours", "textures", "recipe_url"),
    LearningAnnotation: ("resource_url", "feed_url"),
    LanguageEntry: ("kind", "label", "note", "url"),
}


def _rows(query, *fields, **aliases):
    return list(query.order_by("pk").values(*fields, **aliases))


def serialize(owner):
    owned = {"owner": owner}
    saves = UserItem.objects.filter(**owned)
    media = MediaAsset.objects.filter(**owned, state=AssetState.READY)
    referenceable = Q(item__owner=owner) | Q(item__in=public_items())
    library_rows = _rows(
        saves.filter(referenceable),
        "public_id",
        "state",
        "rating",
        "note",
        "favourite",
        "feature_on_home",
        "visibility",
        title=F("item__title"),
        kind=F("item__kind"),
        year=F("item__year"),
        item_ref=F("item__public_id"),
    )
    collections = Collection.objects.filter(**owned)
    chapters = TimelineChapter.objects.filter(**owned)
    memories = Memory.objects.filter(**owned)
    albums = Album.objects.filter(**owned)
    safe_links = Q(saved_item__isnull=True) | Q(saved_item__owner=owner)
    return {
        "format": "lokam-export",
        "version": 1,
        "account": {"username": owner.username, "email": owner.email},
        "profile": _rows(
            Profile.objects.filter(user=owner),
            "introduction",
            "visibility",
            "share_avatar",
            "show_shared_interests",
        ),
        "pages": _rows(
            ProfilePage.objects.filter(profile__user=owner),
            "key",
            "position",
            "enabled",
            "visibility",
        ),
        "library": library_rows,
        "annotations": {
            model._meta.model_name: _rows(
                model.objects.filter(saved_item__owner=owner),
                *fields,
                saved_ref=F("saved_item__public_id"),
            )
            for model, fields in ANNOTATION_FIELDS.items()
        },
        "collections": _rows(
            collections, "public_id", "title", "description", "scope", "visibility"
        ),
        "collection_entries": _rows(
            CollectionItem.objects.filter(
                safe_links, collection__in=collections
            ).filter(
                Q(catalogue_item__isnull=True) | Q(catalogue_item__in=public_items())
            ),
            "position",
            collection_ref=F("collection__public_id"),
            saved_ref=F("saved_item__public_id"),
            item_ref=F("catalogue_item__public_id"),
        ),
        "bookmarks": _rows(
            Bookmark.objects.filter(**owned, collection__in=shared_collections(owner)),
            collection_ref=F("collection__public_id"),
        ),
        "bucket_list": _rows(
            BucketListItem.objects.filter(**owned).filter(
                Q(catalogue_item__isnull=True) | Q(catalogue_item__in=public_items())
            ),
            "public_id",
            "title",
            "position",
            "fulfilled",
            "visibility",
            item_ref=F("catalogue_item__public_id"),
        ),
        "timeline": _rows(
            chapters,
            "public_id",
            "title",
            "summary",
            "start_date",
            "end_date",
            "position",
            "visibility",
        ),
        "timeline_items": _rows(
            TimelineItem.objects.filter(safe_links, chapter__in=chapters).filter(
                Q(memory__isnull=True) | Q(memory__in=memories)
            ),
            "public_id",
            "title",
            "note",
            "kind",
            "occurred_on",
            "position",
            "visibility",
            chapter_ref=F("chapter__public_id"),
            saved_ref=F("saved_item__public_id"),
            memory_ref=F("memory__public_id"),
        ),
        "memories": _rows(
            memories,
            "public_id",
            "title",
            "kind",
            "story",
            "occurred_on",
            "position",
            "visibility",
            "source_url",
            "share_photos",
        ),
        "albums": _rows(albums, "public_id", "title", "description", "position"),
        "media": _rows(media, "public_id", "description"),
        "album_photos": _rows(
            AlbumMedia.objects.filter(album__in=albums, asset__in=media),
            "caption",
            "image_description",
            "position",
            album_ref=F("album__public_id"),
            media_ref=F("asset__public_id"),
        ),
        "memory_photos": _rows(
            MemoryMedia.objects.filter(memory__in=memories, asset__in=media),
            "caption",
            "image_description",
            "position",
            memory_ref=F("memory__public_id"),
            media_ref=F("asset__public_id"),
        ),
        "preferences": _rows(
            ExplicitPreference.objects.filter(user=owner),
            "preference_type",
            theme=F("subject__label"),
        ),
        "discovery": _rows(
            DiscoveryConfiguration.objects.filter(user=owner), "generation"
        ),
        "feedback": _rows(
            RecommendationFeedback.objects.filter(
                user=owner, candidate__in=public_items()
            ),
            "action",
            item_ref=F("candidate__public_id"),
        ),
        "following": _rows(
            Follow.objects.filter(
                unblocked_filter(owner, "target_id"),
                follower=owner,
                target__is_active=True,
            ),
            "state",
            username=F("target__username"),
        ),
        "followers": _rows(
            Follow.objects.filter(
                unblocked_filter(owner, "follower_id"),
                target=owner,
                follower__is_active=True,
            ),
            "state",
            username=F("follower__username"),
        ),
        "blocks": _rows(
            Block.objects.filter(blocker=owner), username=F("target__username")
        ),
        "notifications": _rows(
            Notification.objects.filter(recipient=owner), "created_at"
        ),
    }


@transaction.atomic
def queue_export(owner):
    exports = ExportJob.objects.filter(owner=owner)
    exports.filter(expires_at__lte=timezone.now()).update(payload=None)
    export = ExportJob.objects.create(owner=owner)
    export.worker = enqueue(
        "library-export", export.pk, f"library-export:{export.pk}", owner=owner
    )
    export.save(update_fields=["worker"])
    return export


def downloadable_payload(export):
    payload = export.payload
    ready = {
        str(value)
        for value in MediaAsset.objects.filter(
            owner_id=export.owner_id, state=AssetState.READY
        ).values_list("public_id", flat=True)
    }
    payload["media"] = [
        asset for asset in payload["media"] if asset["public_id"] in ready
    ]
    for key in ("album_photos", "memory_photos"):
        payload[key] = [photo for photo in payload[key] if photo["media_ref"] in ready]
    return payload


@transaction.atomic
def run_export(job):
    if not active_lease(job.pk, job.lease_token).select_for_update().exists():
        return
    export = (
        ExportJob.objects.select_for_update()
        .select_related("owner")
        .get(pk=job.object_id, owner_id=job.owner_id, worker=job)
    )
    if export.expires_at is not None or not export.owner.is_active:
        return
    export.payload = serialize(export.owner)
    export.expires_at = timezone.now() + ARTIFACT_LIFETIME
    export.save(update_fields=["payload", "expires_at"])
