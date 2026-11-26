import uuid

from django.conf import settings
from django.db import models

from apps.core.policies import Visibility


class TimelineChapter(models.Model):
    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    title = models.CharField(max_length=120)
    summary = models.CharField(max_length=1000, blank=True)
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    position = models.PositiveIntegerField(default=0)
    visibility = models.CharField(
        max_length=9, choices=Visibility.choices, default=Visibility.PRIVATE
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(start_date__isnull=True)
                | models.Q(end_date__isnull=True)
                | models.Q(start_date__lte=models.F("end_date")),
                name="timeline_chapter_chronological_dates",
            ),
            models.CheckConstraint(
                condition=models.Q(visibility__in=Visibility.values),
                name="timeline_chapter_valid_visibility",
            ),
        ]


class TimelineItem(models.Model):
    class Kind(models.TextChoices):
        CHILDHOOD = "childhood", "Childhood interest"
        DISCOVERY = "discovery", "Meaningful discovery"
        EXPERIENCE = "experience", "Experience"
        REDISCOVERY = "rediscovery", "Rediscovered interest"
        OTHER = "other", "Other milestone"

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    chapter = models.ForeignKey(
        TimelineChapter, on_delete=models.CASCADE, related_name="items"
    )
    title = models.CharField(max_length=240, blank=True)
    note = models.CharField(max_length=1000, blank=True)
    kind = models.CharField(max_length=12, choices=Kind.choices, default=Kind.OTHER)
    occurred_on = models.DateField(null=True, blank=True)
    position = models.PositiveIntegerField(default=0)
    saved_item = models.ForeignKey(
        "libraries.UserItem", null=True, blank=True, on_delete=models.CASCADE
    )
    memory = models.ForeignKey(
        "memories.Memory", null=True, blank=True, on_delete=models.CASCADE
    )
    visibility = models.CharField(
        max_length=9, choices=Visibility.choices, default=Visibility.PRIVATE
    )

    @property
    def display_title(self):
        if self.saved_item_id:
            return self.saved_item.item.title
        if self.memory_id:
            return self.memory.title
        return self.title

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    title="", saved_item__isnull=False, memory__isnull=True
                )
                | models.Q(title="", saved_item__isnull=True, memory__isnull=False)
                | (
                    models.Q(saved_item__isnull=True, memory__isnull=True)
                    & ~models.Q(title="")
                ),
                name="timeline_entry_exactly_one_target",
            ),
            models.CheckConstraint(
                condition=models.Q(visibility__in=Visibility.values),
                name="timeline_entry_valid_visibility",
            ),
        ]
