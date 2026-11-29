# Native V2 restore audit

Native V2 is the intended sole transfer format for the coach–athlete project.
Legacy support is not safe to remove yet: synthetic restore checks reproduce
validation, duplication and timestamp issues that must be fixed first.

- Date: 2026-11-29
- Source checkpoint: `2983fb1851a1c10bf6951a69b23407c284de9035` (merged PR #1)
- Branch: `test/native-v2-restore-audit`
- Scope: C00 evidence for C02, not implementation of importer fixes or retirement

## Verified native behavior

The native format discriminator is `exportFormat: train-with-me-cloud-v2-native`.
Numeric `version: 2` alone is not sufficient; the V1-compatible cloud export uses
a different format and is rejected by the native commit endpoint.

Synthetic SQLite tests with foreign-key enforcement cover:

- Ordered strength sets, kg/bodyweight/band loads, running distance/time/pace,
  sprint rep distances/times and feeling, notes, and all three goal activities.
- Program templates and instances, moved planned sessions, completion status,
  actual/details JSON, and remapped links to workouts and generated sessions.
- Exact currently exported payload round trips in a UTC test environment, after
  accounting for new destination identifiers and export-time metadata.
- Reimporting the same source export into the same fresh destination without
  duplicating records, and denying unrelated-account export/import requests.

These checks cover the existing native model, not fields it cannot yet store.
They do not establish parity with the earlier app's richer progression/context
features, or certify a PostgreSQL production restore.

## Blocking findings

| Finding | Reproduced behavior | Required next slice |
| --- | --- | --- |
| Invalid dates | An invalid workout date is replaced with today's date | Validate the complete input before persistence; reject without changes |
| Malformed collections | A non-array workouts collection is treated as empty while other collections import | Reject malformed structure; prevent partial success |
| Same-space restoration | Exporting then importing into the original space duplicates workouts | Define native identity handling for source-space restores and test retry/idempotency |
| Timestamp drift | SQLite-naive workout creation timestamps shift by one hour on a Europe/Prague host in the winter fixture | Define UTC serialization and verify SQLite and PostgreSQL behavior |

The four safeguard tests are marked `xfail(strict=True)` with specific reasons.
They document known failures, not accepted behavior or a green safety assessment.
Unexpected success fails the test run so each marker must be removed when its fix
is implemented. Do not deploy a restore guarantee while these gaps remain.

## Remaining legacy dependencies

The native importer/exporter still reads/writes provenance fields such as
`originalV1Id`. Native workout export delegates to the older workout serializer.
The React UI still loads V1 metadata, including goal-related views. Native export
does not include the ImportedV1Metadata collection. Existing records must be
audited and any legacy-only data converted before removing these dependencies;
the athlete's use of native V2 exports alone is not proof that none exist.

No live database or personal backup was inspected. No records, columns,
migrations, endpoints or buttons were deleted. Retain migration history even
when removing active legacy support.

## Validation and next steps

Run from `backend/` with dev dependencies installed:

```sh
python -m pytest -q tests/test_native_v2_restore_audit.py -rx
python -m pytest -q
```

Use synthetic data for the audit. The fixture controls its process timezone and
restores it afterward. Full restored payload comparison keeps ordered sets and
relationships intact; it does not omit training fields to make the test pass.

Fix input validation/atomicity first, then native identity and timestamp handling
in separate reviewable slices. Add PostgreSQL transaction and concurrency checks.
After passing a safe export/restore drill and resolving legacy-only storage,
remove V1 UI/API dependencies in C02. Real-backup manual validation comes later
with an isolated destination, never by overwriting the athlete's active space.
