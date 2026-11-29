# 0004 - Coach Suggestions Instead Of Direct Edits

- Date: 2026-05-19
- Status: accepted

## Context

Coach collaboration is a core V2 goal, but athlete-owned history should remain
under athlete control. Imported V1 history is especially sensitive because it is
historical source data.

## Decision

Coaches can create suggestions. Athletes accept or reject suggestions. Coaches
cannot directly edit athlete history in the initial V2 model.

## Consequences

- Accepted and rejected suggestions require audit events.
- Permission tests must cover coach read access and restricted mutation access.
- Imported historical rows should use `coach_editable = false`.

## Direct training write enforcement

- Updated: 2026-11-29

The initial historical-record-only guard also allowed coaches to modify manual
workouts and other training entities. The read-only MVP requires stronger API
enforcement: only owner/athlete memberships may directly mutate training.

A shared write authorization guard now protects workout creation/update/deletion,
planned-session creation/update/deletion, goal updates, program-template writes,
program scheduling, and scheduled-program removal. Existing import/backfill
guards continue denying coaches. Read endpoints remain available to connected
coaches. Missing or revoked memberships retain the existing not-found response;
denied coach writes return forbidden before mutation. Existing historical-workout
error responses remain compatible, but `source` and `coach_editable` never grant
coach write permission. No schema changes or data migrations are required.

HTTP regression tests use synthetic accounts and an in-memory database. They
cover coach denial, owner access, unrelated-account and anonymous denial,
unchanged exported data after denied writes, manual/imported records with both
legacy flags, coach reads, import/backfill denial, and stale-token access after
membership revocation. The revocation test removes the membership in its fixture;
it does not introduce a disconnect endpoint.

This change does not implement email-link login, comments, invitation consent,
disconnect UI, legacy-schema retirement, or mobile features. Existing proposal
endpoints are unchanged; first-MVP UI exposure and future proposal policy remain
separate work. Route-registration tests now check public OpenAPI paths rather
than assuming FastAPI stores included routers as a flat list of APIRoute objects.
The HTTP suite also checks documented mutation methods and executes real request
handling, so schema checks do not replace authorization tests. Reproducible
dependency resolution remains a separate validation task.

## Revert Notes

This ADR is documentation-only and can be reverted independently.
