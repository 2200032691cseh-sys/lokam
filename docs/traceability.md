# Requirements-to-tests traceability

The [task index](../tasks/README.md) maps all 69 tasks to the original brief. The following selectors map implemented requirements to executable coverage.

| Requirement area | Pytest selector or evidence |
|---|---|
| Product, architecture, schema, providers and setup | LOK-001–005 planning and setup evidence in the task index |
| Platform, identity and background jobs | test_lok_006 through test_lok_010 |
| Private personal sites and sharing | test_lok_011, test_lok_015_published_relationship, test_lok_019 |
| Catalogue, exact IDs, bounded provider calls and fallback | test_lok_012 through test_lok_015 |
| Source-backed relationships and single-user discovery | test_lok_016, test_lok_017, test_lok_024_provider |
| Authorized media and home photographs | test_lok_018, test_lok_019 |
| Books, movies, television and music | test_lok_020 through test_lok_023 |
| History (§5.6) | test_lok_024 covers signed acquisition, owner-only notes, favourites, filtering, chronological constraints and reviewed relationships. The live smoke command is separate. |
| Culture & Heritage (§5.7) | test_lok_025 integration coverage and the lok_025 browser case cover private saves, local-name search, reviewed links, alphabetical display and keyboard reflow. |
| Travel & Map (§5.8) | test_lok_026 and the lok_026 browser case cover visit states, coordinate constraints, private collection scope, map controls, keyboard reflow and tile failure. |
| Food & Cuisine (§5.9) | test_lok_027 and its browser case cover reviewed regional links, private recipes and food notes, restaurant filtering and reflow without JavaScript. |
| Languages (§5.10) | test_lok_028 and its browser case cover Unicode entries, private resource links, known state, citation and no-script reflow. |
| Mythology & Folklore (§5.11) | test_lok_029 and its browser case cover typed private entries, qualified reviewed links and no-script reflow. |
| Philosophy & Psychology (§5.12) | test_lok_030 and its browser case cover cited concepts, reviewed work recommendations, private reflections and no-script reflow. |
| Activities & Experiences (§5.13) | test_lok_031 and its browser case cover undated private saves, memories, reviewed destinations and resources, and keyboard reflow. |
| Learning & Exploration (§5.14) | test_lok_032 and its browser case cover typed formats, URL validation, private notes and feeds, cited discovery and keyboard reflow. |
| Photography & Memories (§5.15) | test_lok_033 covers private album uploads, attachment edits, download and deletion, memory revocation, cross-owner denial and no-script reflow. |
| Collections (§5.16) | test_lok_034 covers mixed ordering, target exclusivity, private entry isolation, cover opt-in, bookmark and discovery revocation, and browser reflow. |
| Favourites (§5.17) | test_lok_035 covers cross-domain filtering, privacy of originating pages, public preview, Home and keyboard reflow. |
| Lifetime Bucket List (§5.18) | test_lok_036 covers supported target kinds, optional fulfillment, ordering, visibility revocation and no-script reflow. |
| Statistics (§5.19) | test_lok_037 covers distinct counts, vocabulary, creator and reviewed-edge derivation, origin revocation, public preview and accessible tables. |
| Personal Timeline (§5.20) | test_lok_038 covers manual-only chapters, optional dates, target constraints, linked-record revocation, previews and no-script reflow. |
| Entity resolution (§8.4) | test_lok_039 covers secondary suggestions, dry-run rollback, reviewed redirects, preserved references, collision refusal and concurrent retries. |
| Multilingual search (§16) | test_lok_040 covers English and Telugu matching, exact IDs, typo fallback, authorized counts and suggestions, EXPLAIN and no-script keyboard submission. |
| Candidate sources (§8.1–§8.5) | test_lok_041 covers typed categories, creator and provider evidence, expiry, withdrawal, local feed ingestion and keyboard filtering. |
| Embedding evaluation (§8.5, §13) | test_lok_042 covers fixture integrity, deterministic baseline and quality gates. The offline E5 runner records measured quality, latency and peak memory. |
| Semantic retrieval (§8.5, §13) | test_lok_043 covers public catalogue versions, database constraints, lexical fallback, and opt-in exact pgvector retrieval and cancellation. |
| Ranking and diversity (§8.6) | test_lok_044 covers stable and bounded mixed results, creator and kind caps, scoped filters, aliases, exploration and preference isolation. |
| Recommendation explanations (§8.7, §18) | test_lok_045 verifies two directional catalogue citations and loss of both paths upon withdrawal. |
| Onboarding and Discover (§6–8) | test_lok_046 covers optional themes, public eligibility, duplicate prevention, scoped filters, owner-only rediscovery and keyboard submission without JavaScript. |
| Feedback and reset (§8.8–8.9) | test_lok_047 covers score changes, dismissal, owner binding, generation fencing, retry and rebuild. |
| Recommendation evaluation (§8.10, §24) | test_lok_048 measures labelled relevance, diversity, coverage, query cost, privacy and evidence correctness. |
| Follows and requests (§6, §11) | test_lok_049 verifies pair transitions, approved follower access, mutual states, owner lists and revocation. |
| Public search and sharing (§6, §11) | test_lok_050 covers eligible links, results, suggestions and revocation when profile or page visibility changes. |
| Shared interests (§5.1, §11) | test_lok_051 covers the Home setting, public overlap, private exclusion and origin-page revocation. |
| Blocking and reporting (§6, §11, §18–19) | test_lok_052 covers bilateral direct and indirect suppression, relationship cancellation, and report throttling and retries. |
| Moderation (§3, §6, §19, §27) | test_lok_053 covers the staff MFA gate, assignment, evidence isolation, removal, appeal, restoration and audit sequence. |
| Essential notifications (§6, §11) | test_lok_054 covers recipient scoping, deduplication, follow revocation, blocking and evidence redaction. |
| Imports (§6–7, §21) | test_lok_055 covers preview, private saves, synthetic format contracts, size rejection and row recovery. Real third-party fixtures remain unverified. |
| Exports (§6, §21) | test_lok_056 covers reauthentication, expiry, media reference rights, a versioned library roundtrip and spreadsheet-like values as JSON. |
| Account erasure (§6, §21) | test_lok_057 covers confirmation, authentication freeze, interrupted object cleanup, shared catalogue preservation and repeatable simulated restore replay. |
| Optional conversation (§10) | test_lok_058 verifies the route is unavailable. The synthetic admission experiment failed its citation and safety checks. |
| Help and policies (§6, §27) | test_lok_059 covers staff-only drafts and support links. Named review and publication are pending. |
| Staging (§23, §26) | test_lok_060 exercises local app, database, storage and worker checks. Hosted account capabilities remain unverified. |
| Backup and restore (§25–26) | test_lok_061 compares encrypted bundle media hashes and replays erasures against a fresh PostgreSQL database. Staging cadence and recovery targets remain open. |
| Operational monitoring (§26) | test_lok_062 covers generic readiness failure, redacted metrics, local incident routing and signing-key rollover. Hosted response is pending. |
| Local accessibility and security (§12, §18–21, §24–25) | test_lok_063 covers automated axe, headings and reflow. test_lok_064 covers headers, CSRF, staff scope and browser login. Manual and hosted checks remain open. |
| Performance (§24–25) | test_lok_065 measures local request, browser and worker baselines. Hosted acceptance remains unverified. |
| Full regression (§24, §32) | test_lok_066 verifies the local account-to-Discover flow with optional inference disabled. The combined suite and release matrix are recorded in testing.md. |
| Pending requirements | LOK-067–069 require hosted beta, reviewers and a live release. |

Passing these checks establishes the behaviours they exercise. The default suite skips opt-in live-provider tests.
