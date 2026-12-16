from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q

from apps.core.policies import Visibility
from apps.profiles.models import Profile

from .models import Block, Follow
from .notifications import Kind, follow_notice


def _locked_peer(actor, username):
    users = get_user_model()
    peer = users.objects.filter(
        username__iexact=username, is_active=True, email_verified=True
    ).first()
    if peer is None or peer.pk == actor.pk:
        return
    locked = list(
        users.objects.select_for_update()
        .filter(pk__in=(actor.pk, peer.pk), is_active=True, email_verified=True)
        .order_by("pk")
    )
    if len(locked) != 2:
        return
    return peer


def _pair(left, right, actor, peer):
    return Q(**{left: actor, right: peer}) | Q(**{left: peer, right: actor})


@transaction.atomic
def change_block(actor, username, *, blocked):
    peer = _locked_peer(actor, username)
    if peer is None:
        return
    if blocked:
        Block.objects.get_or_create(blocker=actor, target=peer)
        Follow.objects.filter(_pair("follower", "target", actor, peer)).delete()
    else:
        Block.objects.filter(blocker=actor, target=peer).delete()


@transaction.atomic
def change_follow(actor, username, action):
    peer = _locked_peer(actor, username)
    if (
        peer is None
        or Block.objects.filter(_pair("blocker", "target", actor, peer)).exists()
    ):
        return
    outgoing = Follow.objects.filter(follower=actor, target=peer)
    incoming = Follow.objects.filter(follower=peer, target=actor)
    if action == "follow":
        immediate = Profile.objects.filter(
            user=peer, visibility=Visibility.PUBLIC
        ).exists()
        follow, created = Follow.objects.get_or_create(
            follower=actor,
            target=peer,
            defaults={
                "state": Follow.State.ACCEPTED if immediate else Follow.State.PENDING
            },
        )
        if created:
            follow_notice(follow, Kind.FOLLOWED if immediate else Kind.REQUEST, peer)
    elif action == "unfollow":
        outgoing.delete()
    elif action == "approve":
        pending = incoming.filter(state=Follow.State.PENDING).first()
        if pending:
            pending.state = Follow.State.ACCEPTED
            pending.save(update_fields=["state"])
            follow_notice(pending, Kind.APPROVED, peer)
    elif action == "reject":
        incoming.filter(state=Follow.State.PENDING).delete()
    elif action == "remove":
        incoming.filter(state=Follow.State.ACCEPTED).delete()
