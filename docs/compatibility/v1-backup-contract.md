# V1 Backup Compatibility Contract

- Producer: [`pbortlov/train-with-me`](https://github.com/pbortlov/train-with-me)
- Consumer: `pbortlov/train-with-me-cloud`
- Supported V1 export version: `2`
- V1 application checkpoint: `22f649e0ed60c5abffa6754b6d57962752509915`
- V1 contract documentation checkpoint:
  `b410439adc6602320cd5f15c7d8e2571fa947f30`
- V2 importer checkpoint: `f426cb3f14c022128a36d1b4b1ea5457662bf17e`
- Verification date: 2026-06-10

The canonical producer contract lives in the V1 repository at:

```text
docs/compatibility/v1-backup-contract.md
```

This document records V2's supported consumer behavior. V2 does not share V1
runtime code and must not read or mutate V1 browser `localStorage`.

## Supported Shape

```json
{
  "version": 2,
  "exportedAt": "ISO-8601 timestamp",
  "workouts": [],
  "goals": {},
  "plannedSessions": [],
  "phaseTemplates": [],
  "phaseInstances": [],
  "uiSettings": {}
}
```

Required:

- `workouts` array.
- `goals` object.

Optional:

- `version`
- `exportedAt`
- `plannedSessions`
- `phaseTemplates`
- `phaseInstances`
- `uiSettings`

Older or unversioned backups remain acceptable when required collections are
valid. Missing optional collections produce warnings or empty collections
rather than invalidating historical workouts and goals.

## Import Guarantees

- Preview reports validity, counts, warnings, and unsupported fields before
  persistence.
- Imports preserve original V1 identifiers.
- Re-importing the same backup does not duplicate records.
- Workouts import before planned sessions so `linkedWorkoutId` can be mapped.
- Goals, phase templates, and phase instances remain attributable to their V1
  identities.
- Date-only training dates are not timezone-shifted.
- Imported history has `source = v1_import`.
- Imported historical rows are not directly coach-editable.
- Unknown optional top-level fields are reported and may be ignored safely.

## Consumer Fixture

V2 owns:

```text
backend/tests/fixtures/train-with-me-backup-sample.json
```

The fixture represents a valid version 2 V1 export and covers workouts, goals,
planned sessions, phase templates, phase instances, and UI settings. It is a
consumer test fixture, not the canonical producer implementation.

## Change Procedure

When V1 changes its backup contract:

1. V1 updates its canonical contract and compatibility tests.
2. V2 updates this document, the fixture, parser/import tests, and mappings.
3. Both repositories record the tested commit IDs.
4. Additive optional fields may remain version 2 when older consumers can
   ignore them.
5. Breaking field removal, rename, meaning, or type changes require a new
   backup version and explicit migration support.
6. Producer release follows successful consumer verification.

## Verified Checks

At the checkpoints above:

- Backend import and application suite: 94 tests passed.
- Frontend typecheck and production build passed.
- Compose configuration and both container image builds passed.
- Manual V1 import, duplicate import, login, and persistence checks passed.
