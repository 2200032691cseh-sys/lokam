from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.catalogue.curation import curate_cited_detail
from apps.catalogue.models import ItemKind, LearningResource
from apps.integrations.learning_feeds import MAX_FEED_BYTES, feed_links


class Command(BaseCommand):
    help = "Import cited learning links from a reviewed local RSS or Atom file."

    def add_arguments(self, parser):
        parser.add_argument("path", type=Path)
        parser.add_argument(
            "--subtype",
            choices=("article", "lecture", "podcast", "video"),
            required=True,
        )
        parser.add_argument("--feed-url", required=True)
        parser.add_argument("--revision", required=True)
        parser.add_argument("--rights", required=True)
        parser.add_argument("--rights-reviewed", action="store_true")

    @transaction.atomic
    def handle(self, *args, **options):
        if not options["rights_reviewed"]:
            raise CommandError("Review the publisher's metadata reuse rights first.")
        try:
            with options["path"].open("rb") as feed:
                links = feed_links(feed.read(MAX_FEED_BYTES + 1))
            if not links:
                raise CommandError("The feed supplied no eligible titled links.")
            feed_url = options["feed_url"]
            for title, link in links:
                curate_cited_detail(
                    public_id=uuid5(NAMESPACE_URL, f"{feed_url}\n{link}"),
                    kind=ItemKind.LEARNING,
                    subtype=options["subtype"],
                    title=title,
                    model=LearningResource,
                    values={"resource_url": link, "feed_url": feed_url},
                    source_url=feed_url,
                    revision=options["revision"],
                    rights=options["rights"],
                )
        except (OSError, ValidationError, ValueError) as error:
            raise CommandError(
                "Check the feed format, citation and existing records."
            ) from error
        self.stdout.write(f"Recorded {len(links)} cited learning links.")
