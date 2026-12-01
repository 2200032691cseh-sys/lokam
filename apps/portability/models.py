import uuid

from django.conf import settings
from django.core.serializers.json import DjangoJSONEncoder
from django.db import models


class ImportJob(models.Model):
    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    worker = models.OneToOneField(
        "jobs.BackgroundJob", null=True, on_delete=models.SET_NULL
    )
    created_at = models.DateTimeField(auto_now_add=True)


class ImportRow(models.Model):
    batch = models.ForeignKey(ImportJob, on_delete=models.CASCADE, related_name="rows")
    number = models.PositiveSmallIntegerField()
    payload = models.JSONField(default=dict)
    outcome = models.CharField(max_length=16, default="pending")
    saved = models.ForeignKey(
        "libraries.UserItem", null=True, on_delete=models.SET_NULL
    )

    class Meta:
        ordering = ["number"]
        constraints = [
            models.UniqueConstraint(
                fields=("batch", "number"), name="portability_unique_import_row"
            ),
            models.CheckConstraint(
                condition=models.Q(
                    outcome__in=["pending", "saved", "existing", "invalid"]
                ),
                name="portability_import_outcome",
            ),
        ]


class ExportJob(models.Model):
    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    worker = models.OneToOneField(
        "jobs.BackgroundJob", null=True, on_delete=models.SET_NULL
    )
    payload = models.JSONField(encoder=DjangoJSONEncoder, null=True)
    expires_at = models.DateTimeField(null=True)
    created_at = models.DateTimeField(auto_now_add=True)


class ErasureMarker(models.Model):
    subject = models.UUIDField(unique=True)
    requested_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True)
