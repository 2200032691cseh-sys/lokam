import uuid

from django.conf import settings
from django.db import models

from apps.core.links import validate_web_link, web_link
from apps.core.policies import Visibility


class Album(models.Model):
    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    title = models.CharField(max_length=120)
    description = models.CharField(max_length=500, blank=True)
    position = models.PositiveIntegerField(default=0)


class Memory(models.Model):
    class Kind(models.TextChoices):
        CHILDHOOD = "childhood", "Childhood memory"
        EXPERIENCE = "experience", "Meaningful experience"
        TRAVEL = "travel", "Travel memory"
        OTHER = "other", "Other memory"

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    title = models.CharField(max_length=120)
    kind = models.CharField(max_length=12, choices=Kind.choices, default=Kind.OTHER)
    story = models.TextField(max_length=5000, blank=True)
    occurred_on = models.DateField(blank=True, null=True)
    position = models.PositiveIntegerField(default=0)
    interests = models.ManyToManyField("libraries.UserItem", blank=True)
    visibility = models.CharField(
        max_length=9, choices=Visibility.choices, default=Visibility.PRIVATE
    )
    share_photos = models.BooleanField(default=False)
    source_url = models.URLField(
        max_length=500, blank=True, validators=[validate_web_link]
    )

    @property
    def source_link(self):
        return web_link(self.source_url)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    kind__in=["childhood", "experience", "travel", "other"]
                ),
                name="memories_known_kind",
            ),
            models.CheckConstraint(
                condition=models.Q(visibility__in=Visibility.values),
                name="memories_known_visibility",
            ),
        ]


class PhotoLink(models.Model):
    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    asset = models.ForeignKey("media.MediaAsset", on_delete=models.CASCADE)
    caption = models.CharField(max_length=500, blank=True)
    image_description = models.CharField(max_length=512, blank=True)
    position = models.PositiveIntegerField(default=0)

    class Meta:
        abstract = True


class AlbumMedia(PhotoLink):
    album = models.ForeignKey(Album, on_delete=models.CASCADE, related_name="photos")

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("album", "asset"), name="memories_unique_album_asset"
            )
        ]


class MemoryMedia(PhotoLink):
    memory = models.ForeignKey(Memory, on_delete=models.CASCADE, related_name="photos")

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("memory", "asset"), name="memories_unique_memory_asset"
            )
        ]
