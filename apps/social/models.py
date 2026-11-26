from django.conf import settings
from django.db import models


class Follow(models.Model):
    class State(models.TextChoices):
        PENDING = "pending", "Pending"
        ACCEPTED = "accepted", "Accepted"

    follower = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="outgoing_follows",
    )
    target = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="incoming_follows",
    )
    state = models.CharField(max_length=8, choices=State.choices)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("follower", "target"), name="social_unique_follow"
            ),
            models.CheckConstraint(
                condition=~models.Q(follower=models.F("target")),
                name="social_follow_distinct_members",
            ),
            models.CheckConstraint(
                condition=models.Q(state__in=["pending", "accepted"]),
                name="social_valid_follow_state",
            ),
        ]
        indexes = [
            models.Index(fields=("target", "state"), name="social_follow_incoming_idx")
        ]
