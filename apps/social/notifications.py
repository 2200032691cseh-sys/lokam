from django.db.models import Q

from apps.core.policies import unblocked_filter

from .models import Follow, Notification

Kind = Notification.Kind


def follow_notice(follow, kind, recipient):
    Notification.objects.get_or_create(
        recipient=recipient,
        dedup_key=f"follow:{follow.pk}:{kind}",
        defaults={"kind": kind, "follow": follow},
    )


def decision_notices(action, report):
    target = report.collection.owner if report.collection_id else report.target_user
    for recipient in {report.reporter, target} - {None}:
        Notification.objects.get_or_create(
            recipient=recipient,
            dedup_key=f"decision:{action.pk}",
            defaults={"kind": Kind.DECISION, "action": action},
        )


def available_notices(user):
    incoming = (
        Q(
            follow__target=user,
            follow__follower__is_active=True,
            follow__follower__email_verified=True,
        )
        & unblocked_filter(user, "follow__follower_id")
        & ~Q(follow__follower__profile__moderation_hidden=True)
    )
    outgoing = (
        Q(
            follow__follower=user,
            follow__target__is_active=True,
            follow__target__email_verified=True,
        )
        & unblocked_filter(user, "follow__target_id")
        & ~Q(follow__target__profile__moderation_hidden=True)
    )
    report = "action__report__"
    case = Q(kind=Kind.DECISION) & (
        Q(**{report + "reporter": user})
        | Q(**{report + "target_user": user})
        | Q(**{report + "collection__owner": user})
    )
    for owner_field in ("reporter_id", "target_user_id", "collection__owner_id"):
        case &= unblocked_filter(user, report + owner_field)
    return (
        Notification.objects.filter(recipient=user)
        .filter(
            (incoming & Q(kind=Kind.REQUEST, follow__state=Follow.State.PENDING))
            | (incoming & Q(kind=Kind.FOLLOWED, follow__state=Follow.State.ACCEPTED))
            | (outgoing & Q(kind=Kind.APPROVED, follow__state=Follow.State.ACCEPTED))
            | case
        )
        .select_related("follow__follower", "follow__target")
        .order_by("-pk")
    )
