# Pibzu database

The local API uses SQLite. Its docs table is keyed by collection and document ID, with a JSON body. Setting PIBZU_FIRESTORE=1 selects Firestore Native using Application Default Credentials. Use a dedicated project per environment. Do not import personal information into tests.

## Access and validation

All apps read and write through FastAPI, even for the guest catalog. The Firestore rules in this directory deny every client operation, including authenticated requests. The Python server SDK uses IAM and bypasses those rules. Protect its identity and check API permissions independently. The API uses Pydantic contracts in [models.py](../backend/models.py), route-level authorization and transaction-scoped document updates in [storage.py](../backend/storage.py). A transaction conflict returns HTTP 409. Refresh state before retrying and reuse the same idempotency key for an unchanged creation request.

The rules are source files. Terraform provisions the database and IAM separately. To apply rules after approval, compare existing rules first and use the Firebase CLI from this directory with an explicit project ID and the firestore:rules target. The deny-all policy will disable any other direct Firestore clients sharing that database.

## Verify locally

Activate the backend Python environment and install its requirements, FFmpeg, curl and JDK 21. From the repository root run:

```sh
./database/check.sh
```

The script verifies the Google emulator archive against its pinned SHA-256, starts a temporary emulator on 127.0.0.1 port 8191, runs the API and rules tests, and stops the process. FIRESTORE_ARCHIVE may point to a cached copy of the same tarball. API tests use synthetic identities, a fresh demo project per test and local media. They exercise review transitions with an injected scanner verdict. Anonymous REST probes directly test denial of list, read, update and delete requests. This does not verify production IAM, Google OAuth, a real scanner, live backup restoration or production query performance.

## Records and indexes

Every record carries a string id. The following describes implemented data, including fields used for lookups. Treat all rows as private except the API's explicit response projections.

| Collections | Record contents and lookup fields |
| --- | --- |
| users, parental_consents | Firebase UID key, adult status, guardian country, expiry and random grant ID. Consent records hold the decision, notice version, approval scope and timestamp |
| screen_time | Profile ID key, current reported day and cumulative milliseconds by random daily source. Replaced or cleared on the next valid day’s sync and removed with the profile. Inactive profiles retain their last report pending a retention policy. |
| child_profiles | Owner UID, nickname, avatar, age group, optional grade, languages, topics and nested parental settings |
| creators, teachers | Registration, country, status and review decision keyed by UID |
| video_assets, videos | Upload owner, byte offsets and type. Video creator_id, status, approved_by, publication times, asset reference, metadata and optional quiz |
| categories, languages, curriculums, country_settings | Identifier, name and active flag. Guest and creator permissions use guest_enabled and creator_enabled. Reopening rotates the corresponding family_epoch or creator_epoch. Creator and lesson review records must match the current creator_epoch |
| app_settings | Initialization marker and configuration including guest limit, maintenance and design choices |
| reactions, bookmarks | Profile and video pair, reaction or saved state. Query by profile_id or video_id |
| comments | Author, optional profile_id, video_id, text and moderation status |
| reports, moderation_logs, audit_logs | Review target, decision or reason, status, actor where applicable and timestamps. Reports include a revision, receipt, optional escalation and final outcome. Older reports start at revision zero. Restrict access to staff identities and incident history |
| automation_jobs, request_keys | Job status and generation inputs. Request digest and target ID for idempotency |
| deletion_requests | UID key, request state and timestamp for operator processing |

API queries currently use document lookups and equality filters supported by automatic single-field indexes. Sorting and slicing occur in application memory. No custom composite indexes are deployed. The emulator cannot validate production index requirements. Measure read counts, replace full scans with indexed cursor queries and exercise large deletion batches in staging before scaling.

## Retention and recovery

Profile removal clears dependent interactions. Account deletion creates a pending operator request. See [the deletion worker](../backend/delete_account.py) for identity and storage cleanup. Audit retention, upload expiry, request-key expiry and deletion deadlines need operator and legal approval. No automatic expiry is claimed for those records.

[Terraform](../infrastructure/core.tf) specifies deletion protection, point-in-time recovery and daily database backups retained for seven days. For a recovery drill, restore into a separate restricted database, deny client access, verify counts, consent state and media references, and reconcile post-backup deletions and quarantines before allowing any reads. Restoring Firestore does not restore Firebase Authentication or media blobs. Keep publishing disabled until those systems agree. Record the measured recovery time and data loss window. Never point a test restore at production clients.

### Local SQLite recovery drill

Run `cd backend && python -m pytest -q tests/test_api.py::test_restore_drill tests/test_restore.py` from the repository root with the local test dependencies installed and PIBZU_TEST_FIRESTORE unset. The drill uses synthetic records and SQLite's backup API in a temporary directory. It never directs the application to the restored database.

For an independent comparison, keep clients offline and prepare two complete, closed SQLite snapshots in a restricted directory. Use a trusted reference containing all changes through the recovery cutoff and a separately restored candidate. Do not copy an active database file without its journal or use the old archive as its own reference.

```sh
python backend/check_restore.py /restricted/latest.sqlite /restricted/restored.sqlite
```

The command opens both inputs read-only and returns zero for nonempty matching records with the expected columns and passing SQLite integrity checks. It compares stored JSON text exactly, so even reformatting can block a match. Exit code 1 blocks the drill. Investigate missing or extra records, replay any later changes from trusted sources in isolation, and repeat. With no current reference, freshness remains unknown. A match alone cannot authorize reopening access or verify Firestore, identities, media, or remote erasure.

### Include private media in an offline drill

Keep writers stopped. Supply two independent local copies of the media root from the same checkpoints as the two databases. Include pending chunks, originals and processed outputs. Keep both trees private, free of links and outside one another.

```sh
python backend/check_restore.py /restricted/latest.sqlite /restricted/restored.sqlite \
  --reference-media /restricted/latest-media --restored-media /restricted/restored-media
```

The paired options compare the file lists and bytes, then check upload lengths, recorded chunk offsets, original sources and active rendered files. The checker reads playlist references from disk and verifies the expected local variants and numbered segments. It never follows remote playlist URLs. A missing caption or segment blocks the drill even if absent in both copies. The checker prints no filenames or record contents. It does not decode media, inspect bundled app assets or establish whether the reference itself is current. Test actual playback and access controls separately before reopening.
