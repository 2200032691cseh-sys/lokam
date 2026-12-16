# Recommendation engine

The initial Discover page computes finite recommendations from a member’s saved public catalogue items. It traverses reviewed public edges up to two hops and matches controlled subject terms. The same item is shown once with its strongest reason. Saved items are excluded, and results and private preference evidence stay in an authenticated, no-store response. The live milestone verified Open Library work OL66554W → Wikidata film Q270385 after review of the adaptation evidence. Set `LOKAM_LIVE_TESTS=1` and run `uv run --env-file .env pytest --ds=config.settings.test -k lok_017` to repeat it with a test database. This fixture requires live providers and is skipped in ordinary CI.

Use explicit favourites, saves, ratings, selected topics, tags, creators, locations, cultures, languages, characters and feedback. Favourites outweigh tentative saves. Normalize total evidence per item to avoid overweighting densely tagged works. Cold start offers curated topics, optional selection and direct search. Keep activity telemetry outside preference scoring.

Generate bounded pools from verified graph paths (two hops initially), metadata overlap, shared creators/entities, provider suggestions, semantic similarity and controlled exploration. Cap fan-out and use permitted predicates. Keep verified facts, provider suggestions, computed similarity and personal connections distinct. Use an initial normalized blend of preference .30, factual .25, metadata/entity .20, semantic .10, provider .05 and novelty .10. Renormalize for methods globally unavailable in the run. Dismissal excludes, negative theme feedback lowers bounded score. Apply stable tie-breaks, creator/domain caps, deduplication and an exploratory slot. Use a separate rediscovery group for saved items.

Authorize before candidate selection and again before reading evidence. Explain via the strongest eligible reason, with verified predicates for facts and qualified language for similarity. Reset clears selections, feedback and snapshots, with a choice to start fresh or rebuild from current saves. Group Discover by domain, subject, history, culture, geography and exploratory themes with finite pages and filters.

Compare multilingual-e5-small on CPU against graph/lexical baseline. Precompute canonical embeddings once per model/content version outside requests; use exact pgvector first and ANN only after measurement. Never embed private notes. Measure precision, cross-domain recall, diversity, coverage, attribution correctness, RAM and latency with English/Telugu, sparse, ambiguous, conflicting, missing data and outage fixtures. Require zero leaked evidence and zero falsely factual explanations. Keep collaborative filtering out of the initial architecture.

## Multilingual lexical search

The global search uses normalized Unicode keys, exact provider identifiers,
prefix rank, substring fallback, PostgreSQL simple full-text search and
trigrams. Aliases, public creators and controlled tags contribute separate
candidate queries. Telugu substring fixtures remain searchable when word
tokenization is incomplete. Catalogue, personal library, public profile
and shared collection scopes apply their current access rules before
ranking, pagination and suggestions. Provider fallback requires a separate
user action.

The local PostgreSQL EXPLAIN test uses 20,001 catalogue titles, populated
indexes and refreshed table statistics. At that scale the search query uses
both the title full-text index and title trigram index. Smaller data can
produce a sequential plan. Staging latency and dataset coverage remain
separate verification tasks. [PostgreSQL trigram indexes](https://www.postgresql.org/docs/17/pgtrgm.html)
[Django full-text search](https://docs.djangoproject.com/en/5.2/ref/contrib/postgres/search/)

## Candidate sources

Discover maps all 21 categories to catalogue kinds and scoped subtypes, public
collections or a separate exploration pool. Candidate sources track reviewed
graph edges, shared tags, credited contributors, provider suggestions and
exploration separately. The operator imports only titles and links from
reviewed UTF-8 RSS 2.0 and Atom files, with 512 KiB and 48-entry limits.

TMDB recommendations can be staged against exact, already-known film or
series IDs. Suggestions expire after at most 30 days and are distinct from
verified graph facts. The display flag defaults off. Activation needs
permitted provider data and official attribution, including approved
branding. Local verification uses fixtures. [TMDB attribution requirements](https://developer.themoviedb.org/docs/faq)
[Movie recommendations](https://developer.themoviedb.org/reference/movie-recommendations)
[TV recommendations](https://developer.themoviedb.org/reference/tv-series-recommendations)
[RSS 2.0 specification](https://www.rssboard.org/rss-specification)
[Atom specification](https://www.rfc-editor.org/rfc/rfc4287)

## CPU embedding evaluation

LOK-042 compared a fixed graph, metadata and lexical baseline with
`intfloat/multilingual-e5-small` on 28 synthetic catalogue snippets and
10 labelled English, Telugu and mixed-script queries. No account content
was used. The model card lists an MIT licence. The pinned revision is
`614241f622f53c4eeff9890bdc4f31cfecc418b3`. The tested artifacts were
`onnx/model.onnx` and `onnx/tokenizer.json`.

| Scope | Baseline P@3 | E5 P@3 | Baseline R@3 | E5 R@3 |
|---|---:|---:|---:|---:|
| All | .533 | .533 | .800 | .800 |
| English | .417 | .583 | .625 | .875 |
| Telugu | .556 | .444 | .833 | .667 |
| Mixed | .667 | .556 | 1.000 | .833 |

The go/no-go limits were at least +.10 recall@3 overall, no precision loss,
Telugu recall of at least two thirds and no regression, warm p95 at most
1,000 ms, and peak memory at most 1,400 MiB. On Windows with an i5-9300H and
two inference threads, model load took 3,505 ms, the first query 22.92 ms,
warm p50 16.36 ms, warm p95 21.65 ms, and indexing 28 passages in batches of
four took 624.88 ms. Peak working set was 1,130.10 MiB.

Keep semantic suggestions disabled. Quality missed the combined and Telugu
gates even though the measured CPU costs were within bounds. This fixture
supports a preliminary decision. Broader evaluation is tracked in LOK-048.

To repeat locally, place the pinned artifacts in the ignored
`models/e5-small-614241f` directory. Verify SHA-256 values
`ca456c06b3a9505ddfd9131408916dd79290368331e7d76bb621f1cba6bc8665`
and `0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39`
respectively and run the isolated evaluator.

```powershell
uv run --locked --with onnxruntime==1.32.0 --with tokenizers==0.23.3 --with numpy==2.5.5 --with psutil==7.2.2 python tests/recommendations/evaluate_embeddings.py models/e5-small-614241f
```

[Pinned model artifacts and licence](https://huggingface.co/intfloat/multilingual-e5-small/tree/614241f622f53c4eeff9890bdc4f31cfecc418b3)

## Experimental semantic retrieval

Keep `LOKAM_SEMANTIC_ENABLED` off outside local experiments until a candidate
passes the quality gate. With the flag on, Discover uses one current public
seed from its bounded library sample. PostgreSQL compares vectors by exact
cosine distance through pgvector with a 100 ms statement budget and at most
24 results. Missing, stale or inaccessible vectors, an unavailable extension
and a cancelled semantic query fall back to catalogue title trigrams and
the existing graph and metadata sources.

The offline operator command encodes the public canonical title, language
and description. It verifies the pinned model files, skips current versions,
and rechecks public status and content before committing each vector. Run
additional batches after catalogue edits. A changed item stops matching its
old vector immediately. PostgreSQL stores coordinates in a constrained
array and casts them to pgvector at query time so default migrations also
work on PostgreSQL installations without pgvector.

```powershell
uv run --locked --with onnxruntime==1.32.0 --with tokenizers==0.23.3 --with numpy==2.5.5 python manage.py precompute_catalogue_embeddings models/e5-small-614241f --limit 100
```

For the opt-in integration check, install pgvector on an isolated PostgreSQL
server and create the `vector` extension in its test database or test database
template. Point the existing `LOKAM_DB_*` settings at that instance and run
`uv run --locked pytest -q -k lok_043` with `LOKAM_TEST_PGVECTOR=1`.

## Ranked result mix

Each canonical item contributes its strongest signal per component. Tags,
creator overlap and lexical matches share the metadata component. Repeated
tags and alternate titles cannot increase the number of results or multiply
their weight. The ranker renormalizes the blend over the components present
in the candidate run. Ties resolve by normalized title and catalogue ID.

The unfiltered list caps an item kind at eight and can reserve one slot for
an unfamiliar kind with publicly credited title evidence. A single author,
director, writer, creator or composer can be credited on at most three results.
Explicit kind and category filters preserve the requested scope and retain
the creator cap.

## Explanations and sources

Discover labels reviewed paths, catalogue subjects and credits, provider
suggestions, computed similarities and exploration. A reviewed relationship
needs current public endpoints and a publicly credited source that still
covers the relationship. Each hop shows its directional catalogue predicate
and a source link when the URL is usable. The provider link uses its own
label. Revoking an edge or its eligible source removes the corresponding
explanation from subsequent requests.

## Onboarding and rediscovery

The signed-in landing page and Discover link to optional theme selection,
profile settings and item search. Members may continue without choosing
themes or modifying their profile. The theme picker offers up to 36
public-catalogue themes plus any still-eligible selections and accepts up to
eight choices. Selected themes can recommend public titles before the first
save. Without evidence, Discover offers up to six independently credited
public starter titles when available.

Rediscovery has a separate view with up to six of the member's own
currently accessible saves, with favourites first. Item type and category
filters bound recommendation views. A title already saved remains excluded
from the recommendation stream.

## Feedback and reset

Dismissal excludes an item from Discover recommendations and curated
starters. “Not interested” reduces its blended score to one quarter and
removes priority for the exploration slot. Feedback applies across Discover
filters. Repeated submissions keep one record per member and item.

Reset clears selected themes and feedback and advances the recommendation
generation. “Start fresh” seeds new recommendations from saves created
after the reset. “Use my saved items” rebuilds from the current library.
Both options preserve saves and Rediscovery. A signed feedback form expires
after one hour and cannot be reused by another member or after a reset.

## Labelled Discover regression

LOK-048 exercises the existing ranker with synthetic English and Telugu
catalogue records, three preference profiles and a cold start. It covers
within-domain and cross-domain results, a duplicate title with an unreviewed
edge, a dismissal, private metadata and disabled provider and semantic inputs.

The local run measured precision@3 of 0.778, recall@3 of 1.000, 3.33
distinct kinds per nonempty result list, 4 of 6 public items reached, and
three exploration slots. It used at most 12 SQL queries and took up to
138.6 ms per profile on the local PostgreSQL instance. The fixture recorded
zero private results or unsupported factual claims. These are synthetic
regression measures. Product relevance and staging capacity still require
representative catalogue data and operational measurements.

Run `uv run --locked --env-file .env pytest -q -k lok_048` to reproduce.
