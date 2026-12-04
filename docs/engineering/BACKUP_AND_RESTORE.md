# Backup and restore

Status: implemented for the database and for uploaded SDS file content (backup format version 2); **off-host storage, automated scheduling and point-in-time recovery remain open**.

This document is the operator contract for protecting EWASCO LIMS data. It covers
what is backed up, how to verify a backup actually restores, and how to run a
recovery.

## Scope

| Covered | Not covered |
| --- | --- |
| PostgreSQL schema, data, sequences and extensions (`pg_dump` custom format) | Off-host replication and object storage |
| Uploaded file bytes (SDS version files and their checksums) copied beside the archive | Point-in-time recovery / WAL archiving |
| A checksummed manifest describing every archive and its uploaded-file inventory | Automated scheduling and alerting in the deployment platform |

The gap that used to exist is closed: an archive now ships with a `files` inventory taken
from the `sds_versions` table, and each inventory entry records whether the source file was
present, its size and SHA-256. The restore drill verifies those entries against the uploads
directory before declaring success.

## Targets

| Metric | Target | Basis |
| --- | --- | --- |
| RPO (max data loss) | 24 hours | daily `pg_dump` |
| RTO (time to restore) | 2 hours | verified restore of a representative database |

Quarterly drills are required to keep these honest. An untested backup is not a
backup.

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | required | Source database |
| `BACKUP_DIR` | `./backups` | Where archives and manifests are written |
| `BACKUP_RETENTION` | `7` | Number of dumps kept per database |
| `PG_BIN_DIR` | unset | Directory holding `pg_dump` / `pg_restore` when not on `PATH` |
| `PG_MAINTENANCE_DB` | `postgres` | Database on the same server used to create the throwaway restore database |

`PG_BIN_DIR` exists because a PostgreSQL client older than the server major
version refuses to run. Keep the client version equal to or newer than the
server.

Credentials are passed to `pg_dump` through `PGHOST`/`PGUSER`/`PGPASSWORD`
environment variables, never as command-line arguments, so they do not appear in
process listings or logs.

## Taking a backup

```bash
cd server
npm run backup
```

On success the script prints a single JSON line (`event: backup_completed`) and
writes two files:

```
backups/ewasco-<database>-<timestamp>.dump
backups/ewasco-<database>-<timestamp>.dump.manifest.json
```

The manifest records the format version, archive size and SHA-256, server and
client versions, table count, migration count and latest applied migration, the
source commit when available, an explicit `scope` block (`includesDatabase`,
`includesUploadedFiles`) and a `files` inventory listing each uploaded file
with stored name, checksum, size and presence.

Ordering guarantees:

1. The dump is written to a `.partial` file and renamed only after it succeeds.
2. `pg_restore --list` must parse the archive; a corrupt dump never gets published.
3. The manifest is written after the archive, so a manifest always describes a
   complete file.
4. Pruning runs last and removes manifest and archive together.

### Schedule

Daily is the minimum. Also take a backup **immediately before every migration or
deployment**, because `src/migrate.js` applies `schema.sql` at container start.

Example cron entry (03:15 daily):

```cron
15 3 * * * cd /app && DATABASE_URL="$DATABASE_URL" BACKUP_DIR=/backups BACKUP_RETENTION=14 node scripts/backup-db.mjs >> /var/log/ewasco-backup.log 2>&1
```

A failed run exits non-zero and prints `event: backup_failed`; alert on that.

## Verifying a backup (restore drill)

```bash
cd server
npm run backup:verify -- --file=backups/ewasco-ewasco-2026-12-01T03-15-00-000Z.dump
# or verify the newest archive:
npm run backup:verify
```

The verifier:

1. Cross-checks the archive against the manifest checksum and byte count.
2. Parses the archive with `pg_restore --list`.
3. Creates a **temporary** database and restores into it with
   `--single-transaction --exit-on-error --no-owner --no-privileges`.
4. Compares the table set, `schema_migrations` count and latest version, and the
   presence of `lims_sample_number_seq`.
5. Verifies every entry of the manifest `files` inventory against the uploads
   directory: missing source files and checksum or size mismatches fail the drill.
6. Optionally proves a known row survived: `--expect-record=<record id>`.
7. Drops the temporary database and prints a JSON report.

It never writes to the source database. A passing run prints
`event: verify_passed` with `failures: []`; a failure exits 1.

The JSON report now includes a `files` block holding the inventory entries and
the failures collected while verifying them; a failing entry surfaces in
`failures` alongside the database-level findings.

Add `--strict-counts` for a full per-table row-count comparison. Only use it
against a quiesced database, otherwise concurrent writes produce false
mismatches.

`--keep` leaves the restored database in place for inspection, which is useful
when diagnosing a failure.

## Real recovery procedure

1. **Stop the application** so nothing writes during recovery.
2. **Preserve the damaged database.** Rename it rather than dropping it; you may
   need it for analysis.
3. **Restore the chosen archive** into a fresh database:

   ```bash
   createdb ewasco_restored
   pg_restore --dbname=ewasco_restored --no-owner --no-privileges --exit-on-error <file>.dump
   ```

4. **Verify before switching over**, using the same checks the drill applies.
5. **Restore the uploads volume snapshot** that was taken with that archive.
6. **Point `DATABASE_URL` at the restored database**, start the application, and
   confirm `/healthz` and `/readyz`.
7. **Log the recovery**: who, when, which archive, checksum, and any accepted
   data loss.

## Verification checklist (drill record)

- [ ] `npm run backup` exits 0 and prints `backup_completed`
- [ ] Manifest checksum matches the archive
- [ ] Backup manifest lists uploaded SDS files with checksums and sizes
- [ ] `npm run backup:verify` prints `verify_passed` with `failures: []`
- [ ] Restore drill fails when an uploaded file is missing or tampered
- [ ] Table counts match (run during a quiet window with `--strict-counts`)
- [ ] A known record is present after restore
- [ ] Restored `/readyz` returns 200 after repointing `DATABASE_URL`
- [ ] Uploads snapshot is from the same window as the dump
- [ ] Drill date, archive name, checksum and operator recorded

## Failure handling

| Symptom | Meaning | Action |
| --- | --- | --- |
| `pg_dump was not found` | client missing or not on `PATH` | install the client or set `PG_BIN_DIR` |
| `server version mismatch` in stderr | client older than server | use a matching/newer client |
| `Checksum mismatch` | archive modified or corrupted after writing | do not restore; take a fresh backup and investigate storage |
| `pg_restore could not read the produced archive` | dump truncated | treat as a failed backup and alert |
| `verify_failed` with missing tables | incomplete restore | do not promote; investigate before deleting the damaged database |

## Remaining gaps

Tracked in issue #34:

- File-level backup for `uploads` (SDS and controlled documents)
- Off-host storage and retention beyond the local directory
- Automated scheduling and alerting in the deployment platform
- Point-in-time recovery if the RPO must drop below 24 hours
- Restore verification in CI against an archive produced from a seeded database
