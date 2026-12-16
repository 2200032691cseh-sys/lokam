# Backup and recovery

Target daily encrypted PostgreSQL custom-format backups and object manifests with checksums to an independent destination. Use consistent DB snapshots and retain corresponding object versions while a snapshot remains recoverable. Separate backup credentials and encryption keys; verify age, checksum, coverage and retention daily. Propose 30 days subject to legal and quota review.

On incident stop writes/jobs, isolate credentials, choose the last verified recovery point, restore DB and objects into a fresh restricted environment, apply erasure markers before opening requests, rotate credentials and invalidate old sessions. Verify row/object counts, sampled hashes, ownership, privacy, reference integrity, worker deduplication and smoke flows. Record measured RPO ≤24h and RTO ≤4h. Drill schema rollback, provider migration and interrupted workers. The Neon restore window alone does not establish these targets.

The erasure journal is a restricted, independently retained directory
configured by `LOKAM_ERASURE_JOURNAL`. Use the current journal with the
restored database and restored private object storage. Set the recovery
app to point only at those isolated resources, keep workers and public
requests disabled, then run `python manage.py replay_erasure_journal --apply`.
Markers address stable account UUIDs and can be applied repeatedly.
The first restorable snapshot for this workflow must include the account
UUID migration. A local replay test does not establish backup retention,
recovery timing or independence from the hosting environment.

### Encrypted bundle drill

Use PostgreSQL 17 client tools and `age`. Pass database connection
parameters through the environment or PostgreSQL service credentials,
keep the private age identity separate from the backup destination, and
use protected scratch storage for temporary plaintext.

```text
uv run --locked python -m scripts.backup.create --writes-stopped --media MEDIA --scratch SCRATCH --recipient AGE_PUBLIC_KEY --output SNAPSHOT.age
uv run --locked python -m scripts.restore.apply --isolated --snapshot SNAPSHOT.age --identity AGE_IDENTITY --target lokam_restore_drill --media NEW_MEDIA --journal CURRENT_JOURNAL --scratch SCRATCH
```

Quiesce app and worker writes before capture. Use a lowercase fresh
`lokam_restore_` database name on the isolated recovery service and a
new media path. The operator supplies the current independent journal
and the recovery environment's Django settings. Both commands verify
manifest checksums. Restore checks the archive structure before creating
the database, imports the dump transactionally, and replays erasure
before reporting its runtime. A failed attempt leaves the environment
isolated for inspection and requires a fresh target for retry.

### Hosted recovery status

Railway staging currently has no persistent media mount or media asset
records. The Trial rejected configuration of a daily volume backup
schedule on a disposable volume. A native volume snapshot belongs to
the same Railway project and environment, so even an eligible plan
needs a separate recovery copy to meet the independent retention
target. [Railway backups](https://docs.railway.com/volumes/backups)

The launch gate requires a durable private media store, an independent
erasure journal, and encrypted snapshots retained separately from
the source. Verify a scheduled snapshot and its expiry policy before
restoring a selected snapshot into an isolated environment.

The local PostgreSQL 17 drill used an encrypted synthetic database and
two linked media objects. It restored the retained row and matching
media hash and removed the erased row and object. Snapshot age was
5.40 seconds and restore with replay took 4.88 seconds. Real staging
backup frequency, protected retention, and RPO/RTO remain unverified.

[age release](https://github.com/FiloSottile/age/releases/tag/v1.3.2)
