from django.contrib.postgres.fields import ArrayField
from django.db import models
from django.db.models.lookups import Exact


class CatalogueEmbedding(models.Model):
    item = models.ForeignKey("catalogue.CatalogueItem", on_delete=models.CASCADE)
    model_revision = models.CharField(max_length=64)
    content_hash = models.CharField(max_length=64)
    coordinates = ArrayField(models.FloatField(), size=384)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("item", "model_revision", "content_hash"),
                name="discover_unique_embedding_version",
            ),
            models.CheckConstraint(
                condition=Exact(models.F("coordinates__len"), 384),
                name="discover_embedding_dimensions",
            ),
        ]


class ProviderSuggestion(models.Model):
    seed = models.ForeignKey(
        "catalogue.CatalogueItem",
        on_delete=models.CASCADE,
        related_name="provider_suggestions",
    )
    target = models.ForeignKey(
        "catalogue.CatalogueItem",
        on_delete=models.CASCADE,
        related_name="provider_suggested_by",
    )
    source = models.ForeignKey("catalogue.CatalogueSource", on_delete=models.CASCADE)
    expires_at = models.DateTimeField()

    class Meta:
        indexes = [
            models.Index(
                fields=("seed", "expires_at"), name="discover_provider_expiry_idx"
            )
        ]
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(seed=models.F("target")),
                name="discover_provider_distinct_items",
            ),
            models.UniqueConstraint(
                fields=("seed", "target", "source"),
                name="discover_unique_provider_suggestion",
            ),
        ]
