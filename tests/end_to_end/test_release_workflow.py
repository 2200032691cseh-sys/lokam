from secrets import token_urlsafe
from urllib.parse import urlsplit

import pytest
from django.core import mail
from django.core.management import call_command
from django.test import Client
from django.urls import reverse

from apps.catalogue.models import CatalogueItem, ItemKind, ItemTag, VocabularyTerm
from apps.jobs.services import claim, finish


@pytest.mark.django_db
def test_lok_066_local_account_save_discover_and_private_boundary(client, settings):
    assert not settings.LOKAM_SEMANTIC_ENABLED
    password = token_urlsafe(20)
    credentials = {"email": "reader@example.test", "password": password}
    assert (
        client.post(
            reverse("accounts:signup"),
            {**credentials, "username": "reader", "password_confirmation": password},
        ).status_code
        == 200
    )
    job = claim()
    assert job.kind == "account-mail"
    call_command("execute_job", str(job.pk), str(job.lease_token))
    assert finish(job)
    link = urlsplit(mail.outbox[-1].body.splitlines()[-1]).path
    assert client.post(link).status_code == 302
    assert client.post(reverse("accounts:login"), credentials).status_code == 302

    book = CatalogueItem.objects.create(
        kind=ItemKind.BOOK, title="River atlas", is_public=True
    )
    film = CatalogueItem.objects.create(
        kind=ItemKind.MOVIE, title="A river film", is_public=True
    )
    theme = VocabularyTerm.objects.create(kind="theme", label="Rivers")
    ItemTag.objects.bulk_create(
        [ItemTag(item=item, term=theme) for item in (book, film)]
    )
    assert (
        client.post(
            reverse("libraries:save-existing", args=[book.public_id])
        ).status_code
        == 302
    )
    result = client.get(reverse("discovery:discover"))
    assert [(row.item, row.method) for row in result.context["recommendations"]] == [
        (film, "metadata")
    ]
    assert "no-store" in result["Cache-Control"]
    outsider = Client()
    assert outsider.get(reverse("discovery:discover")).status_code == 302
    assert outsider.get(reverse("profiles:home", args=["reader"])).status_code == 404
