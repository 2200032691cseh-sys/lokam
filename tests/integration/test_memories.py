from io import BytesIO

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import Client
from django.urls import reverse
from PIL import Image

from apps.accounts.middleware import SESSION_GENERATION_KEY
from apps.catalogue.models import CatalogueItem, ItemKind
from apps.core.policies import Visibility
from apps.jobs.services import claim, finish
from apps.libraries.services import save_item
from apps.media.models import AssetState, MediaAsset
from apps.memories.models import Album, Memory
from apps.profiles.models import PageKey
from apps.profiles.services import create_profile, update_page


def member(username):
    owner = get_user_model().objects.create_user(
        username=username, email=f"{username}@example.test", email_verified=True
    )
    profile = create_profile(owner)
    client = Client()
    client.force_login(owner)
    session = client.session
    session[SESSION_GENERATION_KEY] = owner.session_generation
    session.save()
    return client, profile


def run_media_job(kind):
    job = claim()
    assert job is not None and job.kind == kind
    call_command("execute_job", str(job.pk), str(job.lease_token))
    assert finish(job)


@pytest.mark.django_db
def test_lok_033_album_upload_download_edit_and_deletion(settings, tmp_path):
    settings.STORAGES = {
        **settings.STORAGES,
        "private": {
            "BACKEND": "django.core.files.storage.FileSystemStorage",
            "OPTIONS": {"location": tmp_path},
        },
    }
    owner, profile = member("photographer")
    visitor, _ = member("visitor")
    buf = BytesIO()
    Image.new("RGB", (64, 32), "navy").save(buf, "PNG")
    upload = SimpleUploadedFile("photo.png", buf.getvalue(), content_type="image/png")
    assert (
        owner.post(
            reverse("media:index"), {"image": upload, "description": "Evening sky"}
        ).status_code
        == 302
    )
    run_media_job("process-media")
    asset = MediaAsset.objects.get(owner=profile.user)
    assert asset.state == AssetState.READY
    response = owner.post(
        reverse("memories:album-new"), {"title": "Sky photos", "position": 0}
    )
    assert response.status_code == 302
    album = Album.objects.get(owner=profile.user)
    assert visitor.get(response.url).status_code == 404
    attach = reverse("memories:album-photo-add", args=[album.public_id])
    create = owner.post(
        attach, {"asset": asset.pk, "caption": "Twilight", "position": 2}
    )
    assert create.status_code == 302
    assert (
        "asset"
        in owner.post(attach, {"asset": asset.pk, "position": 3}).context["form"].errors
    )
    photo = album.photos.get()
    edit = reverse("memories:album-photo-edit", args=[album.public_id, photo.public_id])
    assert (
        owner.post(
            edit,
            {
                "asset": asset.pk,
                "caption": "Edited caption",
                "image_description": "Blue evening sky",
                "position": 1,
            },
        ).status_code
        == 302
    )
    album_html = owner.get(response.url).content.decode()
    assert "Edited caption" in album_html and 'alt="Blue evening sky"' in album_html
    download = reverse("media:image", args=[asset.public_id, "large"]) + "?download=1"
    assert visitor.get(download).status_code == 404
    result = owner.get(download)
    assert (
        result.status_code == 200
        and "attachment" in result.headers["Content-Disposition"]
    )
    with Image.open(BytesIO(b"".join(result.streaming_content))) as image:
        assert image.size == (64, 32)
    assert owner.post(edit, {"action": "delete"}).status_code == 302
    assert not album.photos.exists() and MediaAsset.objects.filter(pk=asset.pk).exists()
    assert (
        owner.post(reverse("media:delete", args=[asset.public_id])).status_code == 302
    )
    run_media_job("delete-media")
    assert not MediaAsset.objects.filter(pk=asset.pk).exists()
    assert owner.post(response.url, {"action": "delete"}).status_code == 302
    assert not Album.objects.filter(pk=album.pk).exists()


@pytest.mark.django_db
def test_lok_033_public_memory_and_photo_require_current_permissions(
    settings, tmp_path
):
    settings.STORAGES = {
        **settings.STORAGES,
        "private": {
            "BACKEND": "django.core.files.storage.FileSystemStorage",
            "OPTIONS": {"location": tmp_path},
        },
    }
    owner, profile = member("writer")
    visitor, other_profile = member("reader")
    profile.visibility = Visibility.PUBLIC
    profile.save(update_fields=["visibility"])
    update_page(
        profile.user, PageKey.MEMORIES, enabled=True, visibility=Visibility.PUBLIC
    )
    interest = save_item(
        profile.user,
        CatalogueItem.objects.create(
            owner=profile.user,
            kind=ItemKind.PLACE,
            title="Private destination",
        ),
    )
    asset = MediaAsset.objects.create(
        owner=profile.user,
        description="Sunset",
        state=AssetState.READY,
        reserved_bytes=10,
        input_bytes=10,
        input_key="staged",
        variants={"small": {"key": "photo.webp", "width": 10, "height": 5}},
    )
    with (tmp_path / "photo.webp").open("wb") as image:
        Image.new("RGB", (10, 5), "navy").save(image, format="WEBP")
    other = MediaAsset.objects.create(
        owner=other_profile.user,
        description="Other photo",
        state=AssetState.READY,
        reserved_bytes=10,
        input_bytes=10,
        input_key="other-staged",
    )
    response = owner.post(
        reverse("memories:memory-new"),
        {
            "title": "A memory",
            "kind": "travel",
            "story": "A memorable evening.",
            "position": 0,
            "visibility": "public",
            "interests": [interest.pk],
        },
    )
    assert response.status_code == 302
    memory = Memory.objects.get(owner=profile.user)
    assert memory.occurred_on is None
    attach = reverse("memories:memory-photo-add", args=[memory.public_id])
    assert (
        "asset"
        in owner.post(attach, {"asset": other.pk, "position": 0}).context["form"].errors
    )
    assert owner.post(attach, {"asset": asset.pk, "position": 0}).status_code == 302
    detail = reverse("memories:detail", args=[profile.user.username, memory.public_id])
    image = reverse(
        "memories:public-photo",
        args=[
            profile.user.username,
            memory.public_id,
            memory.photos.get().public_id,
            "small",
        ],
    )
    assert b"Private destination" in owner.get(detail).content
    assert b"Private destination" not in visitor.get(detail).content
    assert visitor.get(image).status_code == 404
    assert (
        owner.post(
            response.url,
            {
                "title": "A memory",
                "kind": "travel",
                "story": "A memorable evening.",
                "position": 0,
                "visibility": "public",
                "share_photos": "on",
                "interests": [interest.pk],
            },
        ).status_code
        == 302
    )
    result = visitor.get(image)
    assert result.status_code == 200 and "no-store" in result.headers["Cache-Control"]
    assert b"".join(result.streaming_content)
    update_page(
        profile.user, PageKey.MEMORIES, enabled=False, visibility=Visibility.PUBLIC
    )
    assert visitor.get(image).status_code == 404
    assert visitor.get(detail).status_code == 404
