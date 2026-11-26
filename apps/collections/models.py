import uuid

from django.conf import settings
from django.db import models

from apps.core.policies import Visibility


class Collection(models.Model):
    class Scope(models.TextChoices):
        TRAVEL = "travel", "Travel"
        GENERAL = "general", "Cross-domain"

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    title = models.CharField(max_length=120)
    description = models.CharField(max_length=1000, blank=True)
    scope = models.CharField(max_length=8, choices=Scope.choices, default=Scope.TRAVEL)
    visibility = models.CharField(
        max_length=9, choices=Visibility.choices, default=Visibility.PRIVATE
    )
    cover = models.ForeignKey(
        "media.MediaAsset", blank=True, null=True, on_delete=models.SET_NULL
    )
    share_cover = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(scope="general", visibility__in=Visibility.values)
                | models.Q(scope="travel", visibility=Visibility.PRIVATE),
                name="collections_valid_scope_and_visibility",
            ),
        ]


class CollectionItem(models.Model):
    collection = models.ForeignKey(
        Collection, on_delete=models.CASCADE, related_name="entries"
    )
    saved_item = models.ForeignKey(
        "libraries.UserItem", null=True, blank=True, on_delete=models.CASCADE
    )
    catalogue_item = models.ForeignKey(
        "catalogue.CatalogueItem", null=True, blank=True, on_delete=models.CASCADE
    )
    position = models.PositiveIntegerField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("collection", "saved_item"), name="collections_unique_save"
            ),
            models.UniqueConstraint(
                fields=("collection", "position"), name="collections_unique_position"
            ),
            models.UniqueConstraint(
                fields=("collection", "catalogue_item"),
                name="collections_unique_catalogue_item",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    saved_item__isnull=False, catalogue_item__isnull=True
                )
                | models.Q(saved_item__isnull=True, catalogue_item__isnull=False),
                name="collections_exactly_one_entry_target",
            ),
        ]


class Bookmark(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    collection = models.ForeignKey(
        Collection, on_delete=models.CASCADE, related_name="bookmarks"
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("owner", "collection"), name="collections_unique_bookmark"
            )
        ]
