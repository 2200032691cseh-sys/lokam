from django.contrib.auth.models import AnonymousUser

from apps.catalogue.services import public_items
from apps.libraries.services import profile_saves, visible_origin_items
from apps.profiles.services import public_home_profiles


def shared_interests(profile, viewer):
    if (
        not profile.show_shared_interests
        or not viewer.is_authenticated
        or viewer.pk == profile.user_id
    ):
        return ()
    published = {
        row.user_id: row
        for row in public_home_profiles().filter(
            user_id__in=(profile.user_id, viewer.pk)
        )
    }
    if len(published) != 2:
        return ()
    anonymous = AnonymousUser()
    public_saves = []
    for person in published.values():
        public_saves.append(
            profile_saves(person, anonymous)
            .filter(visible_origin_items(person, anonymous))
            .order_by()
            .values("item_id")
        )
    return list(
        public_items()
        .filter(pk__in=public_saves[0])
        .filter(pk__in=public_saves[1])
        .order_by("title_key", "pk")[:8]
    )
