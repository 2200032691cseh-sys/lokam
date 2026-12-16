from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction

from apps.collections.models import Collection
from apps.profiles.models import Profile
from apps.social.notifications import decision_notices

from .models import AuditEvent, ModerationAction, Report

TRIAGE = "moderation.triage_report"
REVIEW = "moderation.review_report"


def can(user, permission):
    return (
        user.is_authenticated
        and user.is_active
        and user.email_verified
        and user.is_staff
        and user.has_perm(permission)
    )


def _record(report, actor, action, reason=""):
    entry = ModerationAction.objects.create(
        report=report, actor=actor, action=action, reason=reason
    )
    AuditEvent.objects.create(report=report, actor=actor, event=action)
    if action in {"close", "remove", "uphold", "restore"}:
        decision_notices(entry, report)


@transaction.atomic
def assign(actor, report_id, username):
    if not can(actor, TRIAGE):
        raise ValidationError("Assignment is unavailable.")
    report = (
        Report.objects.select_for_update()
        .filter(pk=report_id, status__in=(Report.Status.OPEN, Report.Status.APPEALED))
        .first()
    )
    reviewer = (
        get_user_model().objects.filter(username=username, email_verified=True).first()
    )
    if report is None or reviewer is None or not can(reviewer, REVIEW):
        raise ValidationError("Choose an eligible reviewer and case.")
    if reviewer.pk in {report.reporter_id, report.target_user_id} or (
        report.collection_id and report.collection.owner_id == reviewer.pk
    ):
        raise ValidationError("The reviewer is a party to this case.")
    if (
        report.status == Report.Status.APPEALED
        and report.actions.filter(actor=reviewer, action="remove").exists()
    ):
        raise ValidationError("Assign the appeal to a different reviewer.")
    if report.assigned_to_id != reviewer.pk:
        report.assigned_to = reviewer
        report.save(update_fields=["assigned_to"])
        _record(report, actor, "assign")


@transaction.atomic
def decide(actor, report_id, decision, reason):
    if not can(actor, REVIEW):
        raise ValidationError("Review is unavailable.")
    report = (
        Report.objects.select_for_update()
        .filter(pk=report_id, assigned_to=actor)
        .first()
    )
    valid = {
        Report.Status.OPEN: {"close", "remove"},
        Report.Status.APPEALED: {"uphold", "restore"},
    }
    if report is None or decision not in valid.get(report.status, ()):
        raise ValidationError("That decision is unavailable for this case.")
    if decision in {"remove", "restore"}:
        target_rows = (
            Collection.objects.filter(pk=report.collection_id)
            if report.collection_id
            else Profile.objects.filter(user_id=report.target_user_id)
        )
        target = target_rows.select_for_update().get()
        match = {
            "collection_id": report.collection_id,
            "target_user_id": report.target_user_id,
        }
        hidden = (
            decision == "remove"
            or Report.objects.filter(
                **match, status__in=(Report.Status.REMOVED, Report.Status.APPEALED)
            )
            .exclude(pk=report.pk)
            .exists()
        )
        target.moderation_hidden = hidden
        target.save(update_fields=["moderation_hidden"])
    report.status = (
        Report.Status.REMOVED
        if decision in {"remove", "uphold"}
        else Report.Status.CLOSED
    )
    report.save(update_fields=["status"])
    _record(report, actor, decision, reason)


@transaction.atomic
def appeal(user, owned_reports, report_id, reason):
    report = (
        owned_reports.select_for_update(of=("self",))
        .filter(pk=report_id, status=Report.Status.REMOVED)
        .first()
    )
    if report is None or report.actions.filter(action="appeal").exists():
        raise ValidationError("An appeal is unavailable for this case.")
    report.status = Report.Status.APPEALED
    report.assigned_to = None
    report.save(update_fields=["status", "assigned_to"])
    _record(report, user, "appeal", reason)
