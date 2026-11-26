from django import forms
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from .models import Follow
from .services import change_follow


class FollowForm(forms.Form):
    username = forms.CharField(max_length=150)
    action = forms.ChoiceField(
        choices=[
            (action, action)
            for action in ("follow", "unfollow", "approve", "reject", "remove")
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
        change_follow(owner, form.cleaned_data["username"], form.cleaned_data["action"])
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
