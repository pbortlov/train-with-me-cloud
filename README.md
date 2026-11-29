# Train With Me Cloud

This repository contains the database-backed Train With Me V2 application.

The local-first V1 PWA remains independently maintained in the
[`train-with-me`](https://github.com/pbortlov/train-with-me) repository. V2
imports V1 backup JSON but does not share V1 runtime code or browser storage.

## Coach training permissions

Connected coaches can review training but cannot create, edit, delete, schedule,
or complete athlete workouts, plans, goals, or programs through the API. Athlete
and owner write access is unchanged. These checks apply to manual and imported
workouts regardless of legacy edit flags. Unrelated accounts cannot access the
training space, and a revoked membership cannot reuse its old token for access.

Existing suggestion endpoints are a separate proposal workflow, not permission
to directly change training. UI control visibility is not the security boundary;
the server enforces these restrictions. See
[the coach permission decision](docs/adr/0004-coach-suggestions-not-direct-edits.md).

Run the focused HTTP regression checks from `backend/` after installing the dev
dependencies:

```bash
python -m pytest -q tests/test_coach_read_only_http.py
```

## Repository Shape

- `frontend/`: React, Vite, TypeScript, and PWA frontend.
- `backend/`: FastAPI backend.
- `infra/`: local container and OpenShift deployment assets.
- `docs/`: V2 architecture, product, database, import, and ADR notes.

## Local Development

The container stack provides:

- API service
- PostgreSQL service
- frontend service

From `backend/`:

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e ".[dev]"
python -m pytest -q
python -m uvicorn app.main:app --reload
```

From `infra/`:

```bash
docker compose -f compose.yaml up --build
```

The database health endpoint expects `TWM_DATABASE_URL` when checking a real
database. The default points at the local Compose PostgreSQL service.

From `frontend/`:

```bash
npm ci
npm run typecheck
npm run build
npm run dev
```

The local compose stack also includes the frontend container on port `8080`.

## Deployment Direction

V2 is not intended to run on GitHub Pages because it requires backend and
database services. Container and OpenShift assets live under `infra/`.
Configuration names and unresolved external settings are tracked in the
[operational ownership inventory](docs/deployment/operational-ownership-inventory.md).

## V1 Data Migration Direction

The coach–athlete project's new direction is native V2-only transfer. See the
[native V2 restore audit](docs/import/native-v2-restore-audit.md) for the safety
gates and known issues that must be resolved before retiring the currently
implemented legacy support described below.

V2 imports backup JSON exported by the independent V1 application. It does not
read or mutate V1 browser `localStorage` directly.

Imported V1 history should be treated as historical data and marked so coaches
cannot directly edit it.

See [the V1 import strategy](docs/import/v1-import-strategy.md) for the
import flow and the
[V1 backup compatibility contract](docs/compatibility/v1-backup-contract.md)
for the versioned cross-repository boundary.
