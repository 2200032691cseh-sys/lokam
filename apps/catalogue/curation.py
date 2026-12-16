from django.core.exceptions import ValidationError
from django.db import transaction

from .models import CatalogueItem, SourceProvider
from .services import record_source


@transaction.atomic
def curate_cited_detail(
    *,
    public_id,
    kind,
    subtype,
    title,
    model,
    values,
    source_url,
    revision,
    rights,
    relationships=False,
):
    """Create an exact, repeatable operator entry and record its citation."""
    title = title.strip()
    values = {name: value.strip() for name, value in values.items()}
    if not title or len(title) > 240:
        raise ValidationError("Supply a title of at most 240 characters.")
    model(**values).clean_fields(exclude=["item"])
    item, _ = CatalogueItem.objects.get_or_create(
        public_id=public_id,
        defaults={"kind": kind, "subtype": subtype, "title": title, "is_public": True},
    )
    if (
        item.owner_id is not None
        or not item.is_public
        or (item.kind, item.subtype, item.title) != (kind, subtype, title)
    ):
        raise ValidationError("This ID belongs to a different catalogue record.")
    detail, _ = model.objects.get_or_create(item=item, defaults=values)
    if any(getattr(detail, name) != value for name, value in values.items()):
        raise ValidationError("This ID belongs to a different detail record.")
    fields = {"title", "subtype", *(name for name, value in values.items() if value)}
    if relationships:
        fields.add("relationship")
    source = record_source(
        item,
        provider=SourceProvider.MANUAL,
        reference=f"{kind}-metadata",
        revision=revision,
        url=source_url,
        licence=rights,
        fields=fields,
        show_credit=True,
    )
    return item, source
