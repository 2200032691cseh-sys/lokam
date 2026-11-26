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
