from django.conf import settings
from django.contrib.postgres.fields import ArrayField
from django.db import models
from django.db.models.lookups import Exact


class DiscoveryConfiguration(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    generation = models.PositiveBigIntegerField(default=0)
    saved_cutoff = models.PositiveBigIntegerField(default=0)


class RecommendationFeedback(models.Model):
    class Action(models.TextChoices):
        DISMISS = "dismiss", "Dismiss"
        UNINTERESTED = "uninterested", "Not interested"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    candidate = models.ForeignKey("catalogue.CatalogueItem", on_delete=models.CASCADE)
    action = models.CharField(max_length=12, choices=Action.choices)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("user", "candidate"), name="discover_unique_feedback"
            ),
            models.CheckConstraint(
                condition=models.Q(action__in=["dismiss", "uninterested"]),
                name="discover_valid_feedback",
            ),
        ]


class ExplicitPreference(models.Model):
    class Type(models.TextChoices):
        THEME = "theme", "Theme"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="discovery_preferences",
    )
    subject = models.ForeignKey("catalogue.VocabularyTerm", on_delete=models.CASCADE)
    preference_type = models.CharField(
        max_length=12, choices=Type.choices, default=Type.THEME
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("user", "subject", "preference_type"),
                name="discover_unique_explicit_preference",
            ),
            models.CheckConstraint(
                condition=models.Q(preference_type="theme"),
                name="discover_valid_preference_type",
            ),
        ]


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
