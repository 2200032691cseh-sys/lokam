from collections import Counter, defaultdict
from dataclasses import replace

from apps.catalogue.models import ItemPersonRole
from apps.catalogue.services import public_items

WEIGHTS = {
    "preference": 0.30,
    "factual": 0.25,
    "metadata": 0.20,
    "semantic": 0.10,
    "provider": 0.05,
    "novelty": 0.10,
}
COMPONENTS = {
    "relationship": "factual",
    "metadata": "metadata",
    "selected-theme": "metadata",
    "creator": "metadata",
    "lexical": "metadata",
    "semantic": "semantic",
    "provider": "provider",
    "exploration": "novelty",
}
CREATOR_ROLES = (
    ItemPersonRole.Role.AUTHOR,
    ItemPersonRole.Role.DIRECTOR,
    ItemPersonRole.Role.WRITER,
    ItemPersonRole.Role.CREATOR,
    ItemPersonRole.Role.COMPOSER,
)
CREATOR_CAP = 3
KIND_CAP = 8


def _blend(evidence_by_item):
    available = {
        COMPONENTS[row.method]
        for evidence in evidence_by_item.values()
        for row in evidence
    }
    if any(
        row.preference for evidence in evidence_by_item.values() for row in evidence
    ):
        available.add("preference")
    weight = sum(
        value for component, value in WEIGHTS.items() if component in available
    )
    for evidence in evidence_by_item.values():
        strongest = {}
        for row in evidence:
            component = COMPONENTS[row.method]
            best = strongest.get(component)
            if best is None or (row.score, row.preference) > (
                best.score,
                best.preference,
            ):
                strongest[component] = row
        representative = max(
            strongest.values(),
            key=lambda row: WEIGHTS[COMPONENTS[row.method]] * row.score,
        )
        preference = max(row.preference for row in evidence)
        score = (
            sum(WEIGHTS[component] * row.score for component, row in strongest.items())
            + WEIGHTS["preference"] * preference
        )
        yield replace(representative, score=score / weight)


def rank_candidates(evidence_by_item, *, limit, diversify_kinds, uninterested=()):
    ranked = sorted(
        (
            replace(row, score=row.score * 0.25) if row.item.pk in uninterested else row
            for row in _blend(evidence_by_item)
        ),
        key=lambda row: (-row.score, row.item.title_key, row.item.pk),
    )
    if not ranked:
        return []
    creators = defaultdict(set)
    for item_id, person_id in ItemPersonRole.objects.filter(
        item_id__in=evidence_by_item,
        role__in=CREATOR_ROLES,
        person__item__in=public_items(),
    ).values_list("item_id", "person_id"):
        creators[item_id].add(person_id)

    kinds = Counter()
    credits = Counter()
    chosen = []
    explorer = next(
        (
            row
            for row in ranked
            if row.method == "exploration" and row.item.pk not in uninterested
        ),
        None,
    )
    if diversify_kinds and explorer:
        kinds[explorer.item.kind] += 1
        credits.update(creators[explorer.item.pk])

    for row in ranked:
        if diversify_kinds and row is explorer:
            continue
        if diversify_kinds and kinds[row.item.kind] >= KIND_CAP:
            continue
        if any(credits[person] >= CREATOR_CAP for person in creators[row.item.pk]):
            continue
        if len(chosen) >= limit - bool(diversify_kinds and explorer):
            break
        chosen.append(row)
        kinds[row.item.kind] += 1
        credits.update(creators[row.item.pk])
    if diversify_kinds and explorer:
        chosen.append(explorer)
    return chosen
