import uuid

from django.conf import settings
from django.db import models


class Collection(models.Model):
    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    title = models.CharField(max_length=120)


class CollectionItem(models.Model):
    collection = models.ForeignKey(
        Collection, on_delete=models.CASCADE, related_name="entries"
    )
    saved_item = models.ForeignKey("libraries.UserItem", on_delete=models.CASCADE)
    position = models.PositiveIntegerField()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("collection", "saved_item"), name="collections_unique_save"
            ),
            models.UniqueConstraint(
                fields=("collection", "position"), name="collections_unique_position"
            ),
        ]
