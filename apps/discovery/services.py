from collections import defaultdict
from dataclasses import dataclass

from django.conf import settings
from django.contrib.postgres.search import TrigramSimilarity
from django.db.models import OuterRef, Q, Subquery

from apps.catalogue.models import (
    CatalogueItem,
    ItemPersonRole,
    ItemTag,
    Predicate,
    RelationshipEvidence,
)
from apps.catalogue.relationships import supported_public_edges
from apps.catalogue.services import public_items
from apps.core.links import web_link
from apps.libraries.models import SaveState, UserItem

from .categories import category_matches
from .feedback import configuration
from .models import RecommendationFeedback
from .preferences import theme_preferences
from .providers import eligible_provider_suggestions
from .ranking import rank_candidates
from .semantic import similar_items

SEED_LIMIT = 40
EDGE_LIMIT = 240
TAG_LIMIT = 160
RESULT_LIMIT = 24
TENTATIVE = {
    SaveState.WANT_READ,
    SaveState.WANT_WATCH,
    SaveState.WANT_VISIT,
    SaveState.INTEREST,
}


EVIDENCE_LABELS = {
    "relationship": "Reviewed catalogue relationship",
    "metadata": "Catalogue subject match",
    "selected-theme": "Selected theme",
    "creator": "Catalogue credit",
    "provider": "Provider suggestion",
    "semantic": "Computed description similarity",
    "lexical": "Computed title similarity",
    "exploration": "Explore a new subject",
}


@dataclass(frozen=True)
class RelationshipCitation:
    subject: str
    predicate: str
    target: str
    url: str


@dataclass(frozen=True)
class Recommendation:
    item: CatalogueItem
    score: float
    reason: str
    via: CatalogueItem | None = None
    method: str = "relationship"
    source_url: str = ""
    preference: float = 0.0
    citations: tuple[RelationshipCitation, ...] = ()

    @property
    def evidence_label(self):
        return EVIDENCE_LABELS[self.method]


def _preference(saved):
    weight = 0.55 if saved.state in TENTATIVE else 1.0
    if saved.favourite:
        weight += 2.0
    if saved.rating is not None:
        weight += (saved.rating - 3) * 0.15
    return weight / 3.3


def _direct_edge(edge, seed):
    if edge.object_id == seed.pk:
        if edge.predicate == Predicate.ADAPTED_FROM:
            return edge.subject, f"Adaptation of {seed.title}"
        return edge.subject, f"Connected to {seed.title} by a verified relationship"
    if edge.predicate == Predicate.ADAPTED_FROM:
        return edge.object, f"Source work for {seed.title}"
    return (
        edge.object,
        f"Connected to {seed.title} by a verified relationship",
    )


def _citation(edge):
    return RelationshipCitation(
        edge.subject.title,
        edge.get_predicate_display(),
        edge.object.title,
        web_link(edge.citation_url),
    )


def _edges(start):
    evidence = (
        RelationshipEvidence.objects.filter(
            edge_id=OuterRef("pk"),
            source__item__in=public_items(),
            source__show_credit=True,
            source__fields__contains=["relationship"],
        )
        .filter(
            Q(source__item_id=OuterRef("subject_id"))
            | Q(source__item_id=OuterRef("object_id"))
        )
        .order_by("pk")
        .values("source__source_url")[:1]
    )
    return (
        supported_public_edges()
        .filter(Q(subject_id__in=start) | Q(object_id__in=start))
        .annotate(citation_url=Subquery(evidence))
        .filter(citation_url__isnull=False)
        .select_related("subject", "object")
        .order_by("id")[:EDGE_LIMIT]
    )


def _graph_candidates(seeds):
    first_hops = {}
    for edge in _edges(seeds):
        for seed_id in (edge.subject_id, edge.object_id):
            if seed_id not in seeds:
                continue
            seed = seeds[seed_id]
            item, reason = _direct_edge(edge, seed.item)
            score = _preference(seed)
            citation = _citation(edge)
            yield Recommendation(
                item, 1.0, reason, preference=score, citations=(citation,)
            )
            if item.pk not in seeds and (
                item.pk not in first_hops or first_hops[item.pk][1] < score
            ):
                first_hops[item.pk] = (seed, score, citation)

    for edge in _edges(first_hops):
        for node in (edge.subject, edge.object):
            if node.pk not in first_hops:
                continue
            seed, score, citation = first_hops[node.pk]
            item = edge.object if edge.subject_id == node.pk else edge.subject
            yield Recommendation(
                item,
                0.50,
                f"Connected to {seed.item.title} through {node.title}",
                node,
                preference=score,
                citations=(citation, _citation(edge)),
            )


def _content_candidates(seeds):
    terms = {}
    seed_tags = (
        ItemTag.objects.filter(item_id__in=seeds)
        .select_related("term")
        .order_by("id")[:TAG_LIMIT]
    )
    for tag in seed_tags:
        seed = seeds[tag.item_id]
        if tag.term_id not in terms or _preference(terms[tag.term_id]) < _preference(
            seed
        ):
            terms[tag.term_id] = seed
    candidates = (
        ItemTag.objects.filter(term_id__in=terms, item__in=public_items())
        .exclude(item_id__in=seeds)
        .select_related("item", "term")
        .order_by("id")[:TAG_LIMIT]
    )
    for tag in candidates:
        seed = terms[tag.term_id]
        yield Recommendation(
            tag.item,
            0.8,
            f"Shares the catalogue subject {tag.term.label} with {seed.item.title}",
            method="metadata",
            preference=_preference(seed),
        )


def _theme_candidates(owner):
    selected = theme_preferences(owner).values("subject_id")
    tags = (
        ItemTag.objects.filter(
            term_id__in=selected, item__in=public_items(), term__kind="theme"
        )
        .select_related("item", "term")
        .order_by("term__key", "item__title_key", "pk")[:TAG_LIMIT]
    )
    for tag in tags:
        yield Recommendation(
            tag.item,
            1.0,
            f"Matches your selected theme {tag.term.label}",
            method="selected-theme",
            preference=1.0,
        )


def _creator_candidates(seeds):
    people = {}
    base = ItemPersonRole.objects.filter(person__item__in=public_items())
    for credit in (
        base.filter(item_id__in=seeds)
        .select_related("person__item")
        .order_by("pk")[:TAG_LIMIT]
    ):
        seed = seeds[credit.item_id]
        current = people.get(credit.person_id)
        if current is None or _preference(seed) > _preference(current[0]):
            people[credit.person_id] = (seed, credit.person.item)
    for seed, person in people.values():
        yield Recommendation(
            person,
            0.6,
            f"Credited on {seed.item.title}",
            method="creator",
            preference=_preference(seed),
        )
    credits = (
        base.filter(person_id__in=people, item__in=public_items())
        .exclude(item_id__in=seeds)
        .select_related("item", "person__item")
        .order_by("pk")[:TAG_LIMIT]
    )
    for credit in credits:
        seed, person = people[credit.person_id]
        yield Recommendation(
            credit.item,
            1.0,
            f"Shares the credited contributor {person.title} with {seed.item.title}",
            via=person,
            method="creator",
            preference=_preference(seed),
        )


def _provider_candidates(seeds):
    suggestions = (
        eligible_provider_suggestions()
        .filter(seed_id__in=seeds)
        .select_related("target", "source")
        .order_by("-expires_at", "pk")[:TAG_LIMIT]
    )
    for suggestion in suggestions:
        seed = seeds[suggestion.seed_id]
        yield Recommendation(
            suggestion.target,
            1.0,
            f"{suggestion.source.get_provider_display()} suggests this alongside {seed.item.title}",
            method="provider",
            source_url=web_link(suggestion.source.source_url),
            preference=_preference(seed),
        )


def _exploration_candidates(seeds):
    familiar_kinds = {saved.item.kind for saved in seeds.values()}
    items = (
        public_items()
        .filter(sources__show_credit=True, sources__fields__contains=["title"])
        .exclude(kind__in=familiar_kinds)
        .order_by("title_key", "pk")
        .distinct()[:24]
    )
    used_kinds = set()
    for item in items:
        if item.kind in used_kinds:
            continue
        used_kinds.add(item.kind)
        yield Recommendation(
            item, 0.3, "Explore a different catalogue subject", method="exploration"
        )
        if len(used_kinds) == 4:
            break


def _semantic_candidates(seeds, library, kind):
    if not seeds or not settings.LOKAM_SEMANTIC_ENABLED:
        return
    matches = similar_items(seeds, library, kind=kind)
    if matches:
        for match in matches:
            yield Recommendation(
                match.item,
                1 - match.distance,
                "The public catalogue descriptions may cover similar subjects",
                method="semantic",
            )
        return
    seed = next(iter(seeds.values())).item
    fallback = public_items().exclude(pk__in=library.values("item_id"))
    if kind:
        fallback = fallback.filter(kind=kind)
    for item in (
        fallback.filter(title_key__trigram_similar=seed.title_key)
        .annotate(similarity=TrigramSimilarity("title_key", seed.title_key))
        .order_by("-similarity", "title_key", "pk")[:RESULT_LIMIT]
    ):
        yield Recommendation(
            item,
            item.similarity,
            "The catalogue titles use similar wording",
            method="lexical",
        )


def recommend(owner, *, kind="", category="", config=None):
    config = config if config is not None else configuration(owner)
    library = UserItem.objects.filter(owner=owner)
    seeds = {
        saved.item_id: saved
        for saved in library.filter(item__in=public_items(), pk__gt=config.saved_cutoff)
        .select_related("item")
        .order_by("-favourite", "item__title_key", "pk")[:SEED_LIMIT]
    }
    if category == "collections":
        return []
    candidates = defaultdict(list)
    if category == "unexpected":
        generators = (_exploration_candidates(seeds),)
    else:
        generators = (
            _graph_candidates(seeds),
            _content_candidates(seeds),
            _theme_candidates(owner),
            _creator_candidates(seeds),
            _provider_candidates(seeds),
            _semantic_candidates(seeds, library, kind),
        )
    for generator in generators:
        for candidate in generator:
            if (not kind or candidate.item.kind == kind) and category_matches(
                candidate.item, category
            ):
                candidates[candidate.item.pk].append(candidate)
    diversify_kinds = not kind and not category
    if diversify_kinds and candidates:
        for candidate in _exploration_candidates(seeds):
            if candidate.item.pk not in candidates:
                candidates[candidate.item.pk].append(candidate)
    owned = set(
        library.filter(item_id__in=candidates).values_list("item_id", flat=True)
    )
    feedback = dict(
        RecommendationFeedback.objects.filter(
            user=owner, candidate_id__in=candidates
        ).values_list("candidate_id", "action")
    )
    return rank_candidates(
        {
            item_id: evidence
            for item_id, evidence in candidates.items()
            if item_id not in owned
            and feedback.get(item_id) != RecommendationFeedback.Action.DISMISS
        },
        limit=RESULT_LIMIT,
        diversify_kinds=diversify_kinds,
        uninterested={
            item_id
            for item_id, action in feedback.items()
            if action == RecommendationFeedback.Action.UNINTERESTED
        },
    )
