from django.db import models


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
