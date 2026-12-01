# Moderation

Report content/profile with category, optional evidence and minimal identifiers. Rate-limit reporting. Keep the queue restricted, assign cases, record rationale and scope, notify as appropriate, support appeals and re-review by a separate moderator where available. Capture minimal restricted evidence, keep actions append-only, support suspension, removal and restoration, and limit administrator overrides. Handle impersonation, threats/harassment, spam and copyright with documented routes and evidence retention.

Members can report a profile or collection they can currently access.
Submissions allow five distinct reports per member per rolling 24 hours.
An identical retry within that window returns the original confirmation.
Reports retain a typed target, category, bounded optional evidence and
submission time.

Staff must verify a TOTP authenticator before accessing the queue. Grant
`moderation.triage_report` for assignment and `moderation.review_report`
for case review. Triage sees case numbers and status. Assigned reviewers
can see issue evidence and record a decision. A removal hides the affected
profile or collection from other members and anonymous visitors while
retaining the owner's editing and appeal access. A different reviewer must
decide the appeal. Assignments, decisions and appeals append action and
minimal audit records.

An authorized operator enrolls a staff device with
`python manage.py enroll_staff_totp USERNAME`. The command reads the
authenticator secret without echoing it. Enroll in a trusted terminal,
exchange the secret through an approved private channel, and treat the
device database and backups as credential material.

Staff can review the six draft policy pages through the Policy review
navigation link. Before publication, record the reviewer and date for
product, privacy, moderation operations, copyright and legal review.
Confirm the service operator, applicable jurisdiction, named policy
owners, support channels and rights contact. These details remain open.

Before public launch identify jurisdictions and obtain appropriate review of privacy and intermediary obligations, copyright notice/removal, consent, age eligibility, appeals, retention, image and provider terms. Terms, privacy, community guidelines and credits go live after review. Record response ownership, escalation time and access scopes. Legal and moderation staffing decisions remain open.
