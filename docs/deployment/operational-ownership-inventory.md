# Operational Ownership Inventory

- Inventory date: 2026-06-10
- Repository state: extracted V2 repository at `5305e2f`
- Destination repository assumption: `pbortlov/train-with-me-cloud`
- Status: destination settings not created or verified

This inventory records configuration names and ownership boundaries only.
Secret values, credentials, tokens, and private connection strings must not be
added to this document or committed to Git.

## GitHub Repository And CI

Repository-owned workflow:

- `.github/workflows/train-with-me-cloud-validation.yml`
- Pull requests run backend tests, frontend typecheck/build, and container
  build smoke tests.
- Push validation targets the destination `main` branch.
- CI uses Python `3.13` and Node.js `22`.
- Backend dependencies are installed from `backend/pyproject.toml`.
- Frontend dependencies are installed from `frontend/package-lock.json`.

External GitHub settings requiring destination verification:

- Repository owner and final URL.
- Default branch and branch protection rules.
- Required status checks for backend, frontend, and container jobs.
- GitHub Actions permissions and allowed actions policy.
- Deployment environments and approval rules, if used.
- Repository variables and secrets.
- Container registry package permissions and retention policy.

Current workflow does not publish images or deploy. It requires no repository
secret values for validation.

## Container Images And Registry

Owned images:

- `train-with-me-cloud-api`
- `train-with-me-cloud-web`

Current local validation tags:

- `localhost/train-with-me-cloud-api:mvp3`
- `localhost/train-with-me-cloud-web:mvp3`

OpenShift manifests currently use placeholder internal-registry references:

```text
image-registry.openshift-image-registry.svc:5000/replace-project/train-with-me-cloud-api:latest
image-registry.openshift-image-registry.svc:5000/replace-project/train-with-me-cloud-web:latest
```

Before publication or deployment, decide and record:

- Registry hostname and provider.
- Registry namespace/project.
- Immutable image tag convention.
- Authentication mechanism used by CI.
- Image signing, scanning, and retention requirements.
- OpenShift pull permissions or image pull secret name.

Do not replace `replace-project` or publish images until the destination
registry and OpenShift project are explicitly approved.

## Backend Runtime Configuration

Supported environment variables:

- `TWM_APP_NAME`
- `TWM_API_PREFIX`
- `TWM_ENVIRONMENT`
- `TWM_DATABASE_URL`
- `TWM_JWT_SECRET_KEY`
- `TWM_ACCESS_TOKEN_EXPIRE_MINUTES`

Sensitive variables:

- `TWM_DATABASE_URL`
- `TWM_JWT_SECRET_KEY`

The OpenShift backend deployment expects both sensitive values from the
`train-with-me-cloud-secrets` Secret. Production must not use the backend's
development JWT default.

The frontend supports:

- `VITE_API_PROXY_TARGET` for the local Vite development proxy.
- `VITE_API_BASE_URL` when a deployed frontend calls an API at a separate
  origin.

The containerized frontend proxies `/api` to the `api` service and does not
require either frontend variable at runtime.

## PostgreSQL Ownership

Local Compose owns:

- PostgreSQL image `postgres:16`.
- Database name variable `POSTGRES_DB`.
- Database user variable `POSTGRES_USER`.
- Database password variable `POSTGRES_PASSWORD`.
- Named volume `infra_postgres-data`.
- Internal service name `postgres`.
- Published local port `5432`.

OpenShift owns:

- Deployment and Service named `postgres`.
- PersistentVolumeClaim named `postgres-data`.
- PostgreSQL credentials stored in `train-with-me-cloud-secrets`.
- Database schema managed by Alembic from the API startup command.

Before deployment, decide and verify:

- Managed database versus in-cluster PostgreSQL.
- Production database name and owner.
- Storage class, capacity, access mode, and expansion policy.
- Backup location, schedule, retention, encryption, and restore procedure.
- Network access and TLS requirements.
- Migration execution and rollback ownership.

Database backup and restore must be tested before any production cutover.

## OpenShift Ownership

Current manifest-owned resources:

- Backend Deployment `train-with-me-cloud-api`.
- Backend Service `api`.
- Frontend Deployment `train-with-me-cloud-web`.
- Frontend Service `frontend`.
- PostgreSQL Deployment and Service `postgres`.
- PersistentVolumeClaim `postgres-data`.
- Secret name `train-with-me-cloud-secrets`.
- Frontend Route `train-with-me-cloud-web`.
- Backend Route `train-with-me-cloud-api`.

External OpenShift settings requiring approval:

- Cluster API URL.
- Project/namespace.
- Service account and role bindings.
- Image registry project and push/pull permissions.
- Route hostnames and TLS termination.
- DNS ownership.
- Storage class and quota.
- Secret creation and rotation process.
- Deployment rollout, health monitoring, and rollback process.

The checked-in manifests are starter files. They must not be applied unchanged
to a production project.

## Ports And Health Checks

Local published ports:

- PostgreSQL: `5432`
- API: `8000`
- Frontend: `8080`

Health endpoints:

- `GET /api/health`
- `GET /api/db-health`
- Frontend proxy: `GET /api/health` through port `8080`

OpenShift Services expose API port `8000` and frontend port `8080`. Routes
target the named HTTP ports on those Services.

## Secret Inventory

Names only:

- GitHub registry credential or token: not yet defined.
- OpenShift access credential: not yet defined.
- `train-with-me-cloud-secrets` keys:
  - `database-url`
  - `jwt-secret-key`
  - `postgres-db`
  - `postgres-user`
  - `postgres-password`

The exact key names above must be confirmed against
`infra/openshift/secrets.example.yaml` before deployment. The example manifest
must never be populated with real values and committed.

## Ownership Decisions Still Required

- Approve the destination repository owner and URL.
- Select the container registry and immutable tagging policy.
- Select the OpenShift cluster and project.
- Decide whether PostgreSQL is managed or in-cluster.
- Define backup and restore requirements.
- Define CI deployment environments, branch protections, and approvals.
- Define secret storage, access, and rotation ownership.
- Define production route hostnames and TLS.
- Define monitoring, alerting, and rollback responsibility.

Until these decisions are approved, MVP 4 must remain documentation and
validation only.
