import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import Client
from django.urls import reverse
from django_otp.oath import totp
from django_otp.plugins.otp_totp.models import TOTPDevice

from apps.accounts.middleware import SESSION_GENERATION_KEY
from apps.core.policies import Visibility
from apps.moderation.models import AuditEvent, Report
from apps.profiles.models import PageKey
from apps.profiles.services import create_profile, update_page


@pytest.mark.django_db
def test_lok_053_mfa_assignment_scope_and_appeal():
    users = get_user_model()

    def member(name, permission=None):
        user = users.objects.create_user(
            username=name,
            email=f"{name}@example.test",
            email_verified=True,
            is_staff=bool(permission),
        )
        client = Client()
        if permission:
            user.user_permissions.add(
                Permission.objects.get(
                    content_type__app_label="moderation", codename=permission
                )
            )
        client.force_login(user)
        session = client.session
        session[SESSION_GENERATION_KEY] = user.session_generation
        session.save()
        return user, client

    triage, triage_client = member("triage", "triage_report")
    reviewer, review_client = member("reviewer", "review_report")
    appeal_reviewer, appeal_client = member("appealreviewer", "review_report")
    host, host_client = member("host")
    reporter, _ = member("reporter")
    profile = create_profile(host)
    profile.visibility = Visibility.PUBLIC
    profile.save(update_fields=["visibility"])
    update_page(host, PageKey.HOME, enabled=True, visibility=Visibility.PUBLIC)
    report = Report.objects.create(
        reporter=reporter,
        target_user=host,
        category="spam",
        evidence="Restricted evidence",
    )
    queue, verify = reverse("moderation:queue"), reverse("moderation:verify")
    case = reverse("moderation:case", args=[report.pk])
    home = reverse("profiles:home", args=[host.username])

    def verify_member(user, client):
        device = TOTPDevice.objects.create(user=user, name="Test authenticator")
        token = str(totp(device.bin_key)).zfill(6)
        assert (
            client.post(
                verify, {"otp_device": device.persistent_id, "otp_token": token}
            ).url
            == queue
        )

    assert review_client.get(queue).url == verify
    assert host_client.get(queue).status_code == 403
    verify_member(triage, triage_client)
    verify_member(reviewer, review_client)
    assert review_client.get(case).status_code == 404
    assert triage_client.get(case).status_code == 403
    assert b"Restricted evidence" not in triage_client.get(queue).content
    assignment = {"report_id": report.pk, "username": reviewer.username}
    assert review_client.post(queue, assignment).status_code == 403
    assert triage_client.post(queue, assignment).url == queue
    assert b"Restricted evidence" in review_client.get(case).content
    assert (
        review_client.post(
            case, {"decision": "remove", "reason": "Reviewed removal"}
        ).url
        == queue
    )
    assert Client().get(home).status_code == 404
    appeals = reverse("moderation:appeals")
    assert (
        host_client.post(
            appeals, {"report_id": report.pk, "reason": "Please review"}
        ).url
        == appeals
    )
    assert triage_client.post(queue, assignment).context["form"].non_field_errors()
    assignment["username"] = appeal_reviewer.username
    assert triage_client.post(queue, assignment).url == queue
    verify_member(appeal_reviewer, appeal_client)
    assert (
        appeal_client.post(
            case, {"decision": "restore", "reason": "Restored on review"}
        ).url
        == queue
    )
    assert Client().get(home).status_code == 200
    assert list(
        AuditEvent.objects.filter(report=report)
        .order_by("pk")
        .values_list("event", flat=True)
    ) == ["assign", "remove", "appeal", "assign", "restore"]
