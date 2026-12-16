# Privacy and authorization

The profile and page visibility queries also constrain site navigation. Owners can preview the same personal content an anonymous visitor would see and manage a hidden page. Approved followers can access follower-visible records when the containing profile and page also allow access. Pending requests grant no access. Changes apply to subsequent visitor requests.

Members can follow a public profile or request access by username. For
nonpublic profiles, the target approves or declines the request. Owners see
their own incoming requests, followers, outgoing requests and following list.
Mutual means both directions are accepted. Removing a follower or unfollowing
revokes follower access on subsequent reads.

Public profile search and suggestions require both a public profile and an
enabled public Home page. Public collection search applies the same
anonymous eligibility as the share link. Hiding the governing profile or
page removes affected links from subsequent search results and suggestions.

Shared interests on Home default off. With the host's setting enabled,
signed-in visitors with their own public Home can see up to eight exact
catalogue overlaps. Each save and originating page must independently be
public on both sides. Private or follower-only overlap contributes no
count, hint or label.

External search is explicit. The result confirmation is signed for the current member and expires after ten minutes. Manual catalogue entries and their relationships stay owner-only. A visitor sees a shared saved title only when the profile, origin page, relationship and catalogue record all allow access. Notes remain owner-only.

Home photographs require an explicit share setting. Their file endpoint checks profile and Home visibility on every read. Selected favourites and derived connections are limited to visible originating pages, relationships and public related catalogue items. Private recommendations never feed a visitor’s Home view.

Albums and their edit and download links are owner-only. A visitor to a
memory needs current access to the profile, Photography & Memories page and
memory. Its photos also require the memory's photo-sharing opt-in and a
ready asset owned by the same account. Linked personal saves remain visible
only to the owner. Detaching a photo preserves the underlying library asset.

Public collections require a visible profile, enabled public Collections
page and public collection. Only explicit canonical entries appear to
visitors. A cover also needs its own opt-in and a ready asset owned by the
collection owner. Bookmarks and related collections reauthorize at read time.

Default every personal object to private. Owners explicitly publish and preview Public or Approved followers visibility. Compose access across profile, origin page, container, record and rendered dependencies. A public collection can show a separately selected canonical item without exposing a private save. Disabled routes and their derived snippets stay hidden. Centralize scoped queries and action policies; apply them before counts, media reads, snippets, recommendations, export creation/download and conversational retrieval. Generic not-found responses reduce existence leaks. Moderators receive scoped case evidence. Admin access is purpose-scoped and audited.

Block in either direction suppresses the other member's personal surfaces and cancels follows/requests. Serialize pair changes, check current access and invalidate derivative caches. Signed-out visitors to universally public pages cannot be identified as a blocked account. Use private no-store for revocable material and an authorization-checked media endpoint without persistent bearer URLs. Admit third-party links/media based on reviewed IP/referrer handling. Account deletion revokes access, jobs and media; see recovery for backup replay.

Members manage their own blocks in Connections. Blocking cancels follows
and requests in both directions. Unblocking leaves those relationships
cleared. Direct personal views, search and suggestions apply the bilateral
filter to signed-in members.

Notifications are private to the recipient. Follow notices check the
current connection and bilateral blocks before displaying names. An
approval replaces the pending notification, and removing the relationship
removes its notices. Moderation updates carry only generic text and the
appeals link. Reasons, evidence, and staff identities stay in the scoped
case workflow. The inbox excludes updates between blocked members.

Imports stage only the normalized fields needed for preview and saving.
Personal activity dates and raw uploaded files are discarded. A confirmed
batch runs as an owner-scoped job, commits each row separately and clears
processed payloads. New saves are private. Existing saves keep their state,
ratings and visibility. Drafts and row outcomes remain owner-only.

Exports use the versioned `lokam-export` JSON envelope and require the
current password when requesting and downloading a file. The artifact
expires 24 hours after generation. It contains owned records, personal
annotations, relationships and settings, with UUIDs for linked objects.
Ready media owned by the member is exported by reference. Downloads recheck
media ownership and readiness. Binary media, object keys, vendor payloads
and fields intended for copied passages or dialogue are excluded.

Lokam JSON import can read the envelope's `library` section within the
normal import size and row limits. Import preserves notes, favourites,
state and ratings for new saves and leaves visibility private. Other
sections are portable data for the owner. Operators can clear expired
artifacts with `python manage.py expire_data_exports`.

Account deletion requires the current password and explicit confirmation.
The request records a pseudonymous restore marker, freezes authentication
and revokes sessions. A retryable worker deletes linked private objects and
the account's personal data, while shared catalogue records remain.
Reports about other accounts retain their case state with the deleted
reporter's identity and submitted evidence cleared. Backup retention and
legally required retention still require deployment and legal review.
