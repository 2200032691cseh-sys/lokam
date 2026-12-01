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


class Block(models.Model):
    blocker = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="blocks_made"
    )
    target = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="blocks_received",
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("blocker", "target"), name="social_unique_block"
            ),
            models.CheckConstraint(
                condition=~models.Q(blocker=models.F("target")),
                name="social_block_distinct_members",
            ),
        ]


class Notification(models.Model):
    class Kind(models.TextChoices):
        REQUEST = "request", "New follow request"
        FOLLOWED = "followed", "New follower"
        APPROVED = "approved", "Follow request approved"
        DECISION = "decision", "Moderation case updated"

    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    dedup_key = models.CharField(max_length=80)
    kind = models.CharField(max_length=12, choices=Kind.choices)
    follow = models.ForeignKey(Follow, null=True, on_delete=models.CASCADE)
    action = models.ForeignKey(
        "moderation.ModerationAction", null=True, on_delete=models.CASCADE
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("recipient", "dedup_key"), name="social_unique_notice"
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(
                        kind__in=["request", "followed", "approved"],
                        follow__isnull=False,
                        action__isnull=True,
                    )
                    | models.Q(
                        kind="decision", follow__isnull=True, action__isnull=False
                    )
                ),
                name="social_notice_subject_matches_kind",
            ),
        ]
