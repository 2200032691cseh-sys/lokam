from hashlib import file_digest
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db.models import Exists, OuterRef

from apps.catalogue.services import public_items
from apps.discovery.encoder import load_encoder
from apps.discovery.semantic import current_embeddings, encode_item

MODEL_FILES = {
    "model.onnx": "ca456c06b3a9505ddfd9131408916dd79290368331e7d76bb621f1cba6bc8665",  # pragma: allowlist secret
    "tokenizer.json": "0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39",  # pragma: allowlist secret
}


class Command(BaseCommand):
    help = "Precompute a batch of versioned public catalogue embeddings locally."

    def add_arguments(self, parser):
        parser.add_argument("model_dir", type=Path)
        parser.add_argument("--limit", type=int, default=100)

    def handle(self, *args, **options):
        limit = options["limit"]
        if not 1 <= limit <= 1000:
            raise CommandError("The batch limit must be between 1 and 1000.")
        existing = current_embeddings().filter(item_id=OuterRef("pk"))
        pending = list(
            public_items()
            .filter(~Exists(existing))
            .order_by("pk")
            .values_list("pk", flat=True)[:limit]
        )
        if pending:
            for filename, expected in MODEL_FILES.items():
                try:
                    with (options["model_dir"] / filename).open("rb") as artifact:
                        verified = (
                            file_digest(artifact, "sha256").hexdigest() == expected
                        )
                except OSError:
                    verified = False
                if not verified:
                    raise CommandError(
                        f"Model artifact could not be verified: {filename}"
                    )
            try:
                encode = load_encoder(options["model_dir"])
            except ImportError as exc:
                raise CommandError(
                    "Install the optional local encoder dependencies."
                ) from exc
            created = sum(encode_item(item_id, encode) for item_id in pending)
        else:
            created = 0
        self.stdout.write(f"Stored {created} catalogue embeddings.")
