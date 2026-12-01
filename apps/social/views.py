from django import forms
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe

from .models import Block, Follow
from .notifications import available_notices
from .services import change_block, change_follow


@never_cache
@login_required
@require_safe
def notifications(request):
    page = Paginator(available_notices(request.user), 24).get_page(
        request.GET.get("page")
    )
    return render(request, "platform/notifications.html", {"page_obj": page})


class FollowForm(forms.Form):
    username = forms.CharField(max_length=150)
    action = forms.ChoiceField(
        choices=[
            (action, action)
            for action in (
                "follow",
                "unfollow",
                "approve",
                "reject",
                "remove",
                "block",
                "unblock",
            )
        ]
    )


@never_cache
@login_required
@require_http_methods(["GET", "POST"])
def connections(request):
    owner = request.user
    form = FollowForm(
        request.POST if request.method == "POST" else None,
        initial={"username": request.GET.get("username", "")},
    )
    if form.is_valid():
        action = form.cleaned_data["action"]
        username = form.cleaned_data["username"]
        if action in {"block", "unblock"}:
            change_block(owner, username, blocked=action == "block")
        else:
            change_follow(owner, username, action)
        return redirect("social:connections")
    incoming = Follow.objects.filter(
        target=owner, follower__is_active=True
    ).select_related("follower")
    outgoing = Follow.objects.filter(
        follower=owner, target__is_active=True
    ).select_related("target")
    followers = incoming.filter(state=Follow.State.ACCEPTED).order_by(
        "follower__username"
    )
    following = outgoing.filter(state=Follow.State.ACCEPTED).order_by(
        "target__username"
    )
    mutual = set(
        following.filter(target_id__in=followers.values("follower_id")).values_list(
            "target_id", flat=True
        )
    )
    response = render(
        request,
        "profiles/connections.html",
        {
            "form": form,
            "followers": followers,
            "following": following,
            "mutual": mutual,
            "blocked": Block.objects.filter(blocker=owner)
            .select_related("target")
            .order_by("target__username"),
            "requests": incoming.filter(state=Follow.State.PENDING).order_by(
                "follower__username"
            ),
            "pending": outgoing.filter(state=Follow.State.PENDING).order_by(
                "target__username"
            ),
        },
    )
    response.headers["Referrer-Policy"] = "same-origin"
    return response
