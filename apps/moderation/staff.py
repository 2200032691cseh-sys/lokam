from django import forms
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods
from django_otp import login as otp_login
from django_otp.forms import OTPTokenForm

from .models import AuditEvent, Report
from .workflow import REVIEW, TRIAGE, appeal, assign, can, decide


class StaffTokenForm(OTPTokenForm):
    otp_token = forms.CharField(
        label="Authenticator code",
        max_length=8,
        widget=forms.PasswordInput(
            attrs={"autocomplete": "one-time-code", "inputmode": "numeric"}
        ),
    )
    otp_challenge = forms.CharField(required=False, widget=forms.HiddenInput)


class AssignmentForm(forms.Form):
    report_id = forms.IntegerField(min_value=1, widget=forms.HiddenInput)
    username = forms.CharField(label="Reviewer username", max_length=150)


class ReasonForm(forms.Form):
    reason = forms.CharField(max_length=1000, widget=forms.Textarea(attrs={"rows": 4}))


class DecisionForm(ReasonForm):
    decision = forms.ChoiceField(
        choices=[
            ("close", "Close"),
            ("remove", "Remove from sharing"),
            ("uphold", "Uphold removal"),
            ("restore", "Restore access"),
        ]
    )


def _staff(user):
    if not (can(user, REVIEW) or can(user, TRIAGE)):
        raise PermissionDenied


def _render(request, template, context):
    response = render(request, f"moderation/{template}.html", context)
    response.headers["Referrer-Policy"] = "same-origin"
    return response


@never_cache
@login_required
@sensitive_post_parameters("otp_token")
@require_http_methods(["GET", "POST"])
def verify(request):
    _staff(request.user)
    form = StaffTokenForm(
        request.user,
        request=request,
        data=request.POST if request.method == "POST" else None,
    )
    if form.is_valid():
        request.session.cycle_key()
        otp_login(request, request.user.otp_device)
        AuditEvent.objects.create(actor=request.user, event="otp_verified")
        return redirect("moderation:queue")
    return _render(request, "verify", {"form": form})


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def queue(request):
    user = request.user
    _staff(user)
    if not user.is_verified():
        return redirect("moderation:verify")
    triage = can(user, TRIAGE)
    form = AssignmentForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and not triage:
        raise PermissionDenied
    if form.is_valid():
        try:
            assign(user, **form.cleaned_data)
        except ValidationError as exc:
            form.add_error(None, exc)
        else:
            return redirect("moderation:queue")
    rows = Report.objects.filter(
        status__in=(Report.Status.OPEN, Report.Status.APPEALED)
    )
    if not triage:
        rows = rows.filter(assigned_to=user)
    page = Paginator(rows.order_by("pk"), 24).get_page(request.GET.get("page"))
    return _render(request, "queue", {"page_obj": page, "triage": triage, "form": form})


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def case(request, report_id):
    user = request.user
    if not can(user, REVIEW):
        raise PermissionDenied
    if not user.is_verified():
        return redirect("moderation:verify")
    report = get_object_or_404(Report, pk=report_id, assigned_to=user)
    form = DecisionForm(request.POST if request.method == "POST" else None)
    if form.is_valid():
        try:
            decide(user, report_id, **form.cleaned_data)
        except ValidationError as exc:
            form.add_error(None, exc)
        else:
            return redirect("moderation:queue")
    return _render(request, "case", {"report": report, "form": form})


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def appeals(request):
    owner = request.user
    owned = Report.objects.filter(Q(target_user=owner) | Q(collection__owner=owner))
    cases = owned.filter(status=Report.Status.REMOVED).exclude(actions__action="appeal")
    form = ReasonForm(request.POST if request.method == "POST" else None)
    if form.is_valid():
        key = request.POST.get("report_id", "")
        if key.isascii() and key.isdecimal() and len(key) <= 18:
            try:
                appeal(owner, owned, int(key), **form.cleaned_data)
            except ValidationError as exc:
                form.add_error(None, exc)
            else:
                return redirect("moderation:appeals")
        else:
            form.add_error(None, "Choose a valid case.")
    return _render(
        request, "appeals", {"cases": cases.order_by("-pk")[:24], "form": form}
    )
