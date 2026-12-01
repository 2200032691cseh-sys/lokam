from django.conf import settings
from django.db import models


class Report(models.Model):
    class Status(models.TextChoices):
        OPEN = "open", "Open"
        CLOSED = "closed", "Closed"
        REMOVED = "removed", "Removed"
        APPEALED = "appealed", "Appealed"

    class Category(models.TextChoices):
        HARASSMENT = "harassment", "Harassment or threats"
        SPAM = "spam", "Spam"
        IMPERSONATION = "impersonation", "Impersonation"
        COPYRIGHT = "copyright", "Copyright or other rights"
        OTHER = "other", "Other"

    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="submitted_reports",
    )
    target_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="profile_reports",
    )
    collection = models.ForeignKey(
        "collections.Collection", null=True, blank=True, on_delete=models.CASCADE
    )
    category = models.CharField(max_length=16, choices=Category.choices)
    evidence = models.CharField(max_length=1000, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="assigned_reports",
    )
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.OPEN)

    class Meta:
        permissions = [
            ("triage_report", "Can assign reports"),
            ("review_report", "Can review assigned reports"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(target_user__isnull=False, collection__isnull=True)
                    | models.Q(target_user__isnull=True, collection__isnull=False)
                ),
                name="moderation_report_has_one_target",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    category__in=[
                        "harassment",
                        "spam",
                        "impersonation",
                        "copyright",
                        "other",
                    ]
                ),
                name="moderation_valid_report_category",
            ),
        ]
        indexes = [
            models.Index(
                fields=("reporter", "created_at"), name="moderation_report_rate_idx"
            )
        ]


class ModerationAction(models.Model):
    report = models.ForeignKey(Report, on_delete=models.CASCADE, related_name="actions")
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL
    )
    action = models.CharField(max_length=16)
    reason = models.CharField(max_length=1000, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class AuditEvent(models.Model):
    report = models.ForeignKey(Report, null=True, on_delete=models.SET_NULL)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL
    )
    event = models.CharField(max_length=32)
    created_at = models.DateTimeField(auto_now_add=True)
