from django.apps import apps
from django.db import models
from django.db.models import Q


class Visibility(models.TextChoices):
    PRIVATE = "private", "Private"
    FOLLOWERS = "followers", "Approved followers"
    PUBLIC = "public", "Public"


def viewer_owns(viewer, owner_id):
    return viewer.is_authenticated and viewer.pk == owner_id


def access_filter(viewer, *, owner_field, visibility_field="visibility"):
    public = Q(**{visibility_field: Visibility.PUBLIC})
    if not viewer.is_authenticated:
        return public
    follow = apps.get_model("social", "Follow")
    approved = follow.objects.filter(
        follower=viewer, state=follow.State.ACCEPTED, target__is_active=True
    ).values("target_id")
    followers = Q(
        **{f"{owner_field}__in": approved, visibility_field: Visibility.FOLLOWERS}
    )
    return public | Q(**{owner_field: viewer.pk}) | followers
