import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from apps.collections.models import Collection
from apps.core.policies import Visibility
from apps.profiles.models import PageKey
from apps.profiles.services import create_profile, update_page


@pytest.mark.django_db
def test_lok_050_search_and_links_follow_current_public_access(client):
    owner = get_user_model().objects.create_user(
        username="sharedreader", email="reader@example.test", email_verified=True
    )
    profile = create_profile(owner)
    profile.visibility = Visibility.PUBLIC
    profile.save(update_fields=["visibility"])
    update_page(owner, PageKey.HOME, enabled=True, visibility=Visibility.PUBLIC)
    update_page(owner, PageKey.COLLECTIONS, enabled=True, visibility=Visibility.PUBLIC)
    collection = Collection.objects.create(
        title="Gardens anthology",
        owner=owner,
        visibility=Visibility.PUBLIC,
        scope=Collection.Scope.GENERAL,
    )
    home = reverse("profiles:home", args=[owner.username])
    shelf = reverse("collections:detail", args=[collection.public_id])
    search = reverse("search:index")
    suggest = reverse("search:suggest")
    profile_terms = {"scope": "profiles", "query": "sharedreader"}
    shelf_terms = {"scope": "collections", "query": "gardens"}
    for path, terms in ((home, profile_terms), (shelf, shelf_terms)):
        assert path.encode() in client.get(search, terms).content
        assert client.get(suggest, terms).json()["suggestions"]
        assert client.get(path).context["public_link"] == f"http://testserver{path}"

    update_page(owner, PageKey.HOME, enabled=False, visibility=Visibility.PUBLIC)
    assert client.get(home).status_code == 404
    assert client.get(search, profile_terms).context["page_obj"].paginator.count == 0
    assert client.get(suggest, profile_terms).json() == {"suggestions": []}
    profile.visibility = Visibility.FOLLOWERS
    profile.save(update_fields=["visibility"])
    assert client.get(shelf).status_code == 404
    assert client.get(search, shelf_terms).context["page_obj"].paginator.count == 0
    assert client.get(suggest, shelf_terms).json() == {"suggestions": []}
