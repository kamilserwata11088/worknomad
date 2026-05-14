# WorkNomad Photo Classification Platform (Home Assessment)

This repository implements a **cloud-deployable**, **web-based** photo submission platform with **multiple Python microservices**, **PostgreSQL**, **object storage (MinIO / S3-compatible)**, an **Nginx edge gateway**, **Docker Compose** for local integration, **Kubernetes reference manifests**, and a **GitHub Actions CI/CD pipeline** (lint, tests, multi-image build, optional registry push).

The goal is to demonstrate **clear API boundaries**, **validation**, **security-minded defaults**, **operational packaging**, and **documentation** suitable for a senior engineer take-home.

## What you get (mapped to the brief)

- **User journey**: register/login (JWT), submit a photo + metadata, persisted metadata in Postgres + photo bytes in object storage, **classification result** returned and stored.
- **Admin journey**: admin-only listing with **filters** (age range, gender exact match, place/country substring), view metadata + classification + timestamps + **storage reference**, view photos via authenticated streaming endpoint.
- **Microservices (3 + edge)**:
  - `auth`: identity, password hashing, JWT issuance, optional admin seed.
  - `submission`: uploads, persistence, admin queries, orchestration call to classifier, MinIO integration.
  - `classification`: isolated image validation + deterministic heuristic “classification” (explainable demo).
  - `gateway` (Nginx): TLS termination hook point (TLS commonly terminated at cloud LB/Ingress), rate limits, routing, security headers.
- **CI/CD**: GitHub Actions runs **Ruff** + **pytest**, builds **Docker images** for each service + web UI, and can **push to GHCR** (see `.github/workflows/ci.yml`). A **Kubernetes deploy job** is present but **disabled by default** (`if: false`) until you wire a kubeconfig/secret.

## Quick start (Docker Compose)

1. Copy environment template:

```bash
cp .env.example .env
```

2. Edit `.env` and set at least:

- `JWT_SECRET` (long random string)
- `POSTGRES_PASSWORD` (strong value)
- `SEED_ADMIN_EMAIL` / `SEED_ADMIN_PASSWORD` (so you can log into the Admin UI)

3. Start the stack:

```bash
docker compose up --build
```

4. Open the UI:

- `http://localhost:8080`

5. Sign in using the seeded admin credentials from `.env` (or register a normal user).

### OpenAPI / Swagger

Each FastAPI service exposes `/docs` and `/redoc` **inside the Docker network**. For local browsing, port-forward an individual service while developing, for example:

```bash
docker compose port auth 8000
# or temporarily publish ports in compose for local inspection
```

The assessment explicitly calls out Swagger as “nice to have”; the services ship with FastAPI’s automatic OpenAPI.

## Architecture (how components talk)

```mermaid
flowchart LR
  U[Browser] --> G[Nginx gateway :8080]
  G -->|/api/v1/auth/*| A[auth :8000]
  G -->|/api/v1/*| S[submission :8000]
  S -->|HTTP multipart| C[classification :8000]
  S -->|S3 API| M[MinIO :9000]
  S -->|SQL| P[(PostgreSQL)]
  A -->|SQL users table| P
```

### draw.io diagram (deliverable)

Import `docs/architecture.drawio` into [diagrams.net](https://app.diagrams.net/) (draw.io). It is intentionally simple so you can extend it while recording your walkthrough.

## Endpoint map (through the gateway)

The gateway strips the `/api/v1/...` prefix according to `infra/nginx/gateway.conf`.

### Auth service (`/api/v1/auth/...` → upstream `/...`)

- `POST /api/v1/auth/register` JSON `{ "email": "...", "password": "..." }`
- `POST /api/v1/auth/token` OAuth2 password form (`username` = email, `password` = password)
- `GET /api/v1/auth/health`

JWT payload includes:

- `sub`: user id (UUID string)
- `role`: `"user"` or `"admin"`

### Submission service (`/api/v1/...` → upstream `/...`)

User:

- `POST /api/v1/submissions` multipart upload + metadata (Bearer token)
- `GET /api/v1/submissions` list own submissions
- `GET /api/v1/submissions/{id}` fetch own submission metadata
- `GET /api/v1/submissions/{id}/photo` stream photo (Bearer token)

Admin:

- `GET /api/v1/admin/submissions` list + filters (`age_min`, `age_max`, `gender`, `place_of_living`, `country_of_origin`, optional ISO timestamps)
- `GET /api/v1/admin/submissions/{id}/photo` stream photo (admin Bearer token)

### Classification service (internal)

- `POST /classify` multipart image (called server-to-server by `submission`)

## Database choice + schema notes

**PostgreSQL** is used because the workload is relational (users, submissions, filtering), benefits from **concurrent writers**, **strong constraints**, and mature **indexing** for admin search.

This repo uses **one database** (`worknomad`) with **separate tables owned by different services** (`users` vs `submissions`) to keep the demo operable while still reflecting a realistic migration path to **database-per-service** if the organization grows.

### Indexing strategy (submission)

Filters in the admin UI map to columns indexed in Alembic:

- `age` (range filters)
- `gender` (exact match)
- `place_of_living`, `country_of_origin` (substring / `ILIKE`)
- `created_at` (time window filters)
- `user_id` (ownership queries)

**Note**: `ILIKE '%term%'` cannot always use a plain btree index efficiently; a production system might add `pg_trgm` GIN indexes or move “search” to a dedicated search store. This is called out intentionally to show you understand the trade-off.

## Object storage

Photos are stored in **MinIO** under keys like:

`{user_id}/{submission_id}.jpg`

The browser **does not** receive presigned public URLs; the UI fetches images using **Authorization** headers and `blob:` URLs.

## Safety rules (what / where / why)

| Rule | Where | Why |
| --- | --- | --- |
| Password hashing (bcrypt) | `services/auth` | Prevent reversible storage of credentials |
| JWT auth for APIs | `services/submission` | Stateless auth between services at the edge; avoids trusting client claims without verification |
| Admin authorization | `services/submission` | Central enforcement of `role == admin` for admin routes |
| Upload size cap (5MB) + MIME allowlist | `classification`, `submission`, Nginx `client_max_body_size` | Reduce DoS risk and block obviously wrong types early |
| Magic-byte validation + PIL verify | `classification` | Reduce “polyglot” uploads and malformed payloads |
| Strip tags + HTML escape metadata | `services/submission` (`sanitize.py`) | Reduce stored XSS risk if data is ever rendered outside strict contexts |
| Rate limiting | `infra/nginx/gateway.conf` | Basic abuse protection on hot endpoints |
| Security headers | `infra/nginx/gateway.conf` | Baseline browser protections (`nosniff`, `DENY` framing, referrer policy) |
| Internal classifier not exposed publicly | compose networking + gateway routes | Shrinks attack surface; keeps ML/heavy validation behind trusted hop |

## Kubernetes strategy (cloud deployable)

Reference manifests live in `infra/k8s/`.

Recommended production posture:

- **Deployments + PodDisruptionBudgets** for each stateless service (`auth`, `submission`, `classification`, `gateway`, `web`).
- **HPA** on `submission` and `gateway` first (typically most traffic-sensitive).
- **Secrets** via Kubernetes `Secret` objects (or better: cloud secret manager + CSI driver). Never commit real secrets; use sealed-secrets/external-secrets in real environments.
- **ConfigMaps** for non-secret service URLs (e.g., internal DNS names).
- **Ingress** (cloud LB) terminates TLS and forwards to `gateway`.
- **Observability**:
  - structured JSON logs to stdout (add request id middleware in a “next iteration”)
  - Prometheus metrics via `prometheus-fastapi-instrumentator` (not added here to keep scope tight)
  - traces via OpenTelemetry (same note)

## CI/CD

Workflow: `.github/workflows/ci.yml`

- **Lint**: `ruff check …`
- **Tests**: `pytest` in `services/classification`
- **Docker**: build/push `ghcr.io/<lowercase owner/repo>-<service>:sha-…` and `:latest` on `main`

To enable Kubernetes deployment from CI, flip `deploy.if` to `true` and add kube credentials as GitHub Actions secrets, then `kubectl apply -f infra/k8s/`.

## Screen recording checklist (what reviewers look for)

- Show `.env.example` → `.env` and explain secrets.
- `docker compose up --build`, wait for healthy postgres + bucket init.
- Register user, login, submit photo, show classification output.
- Login as admin, filter submissions, open thumbnails.
- Open architecture diagram and narrate traffic + trust boundaries.
- Open CI workflow and describe what runs on each PR.

## Local development (optional)

### Web UI only (Vite dev server)

```bash
cd web
npm install
npm run dev
```

Vite proxies `/api` to `http://127.0.0.1:8080` (see `web/vite.config.ts`), matching the gateway routes.

## Troubleshooting

- **Compose warnings about unset vars**: ensure `.env` exists (Compose loads it automatically when present).
- **Admin UI shows “Admin access required”**: you are not logged in as the seeded admin user.
- **MinIO errors on first boot**: wait for `minio-init` to finish creating the bucket; `submission` retries bucket creation on startup as a safety net.

## License

This project scaffold is provided for assessment purposes unless you choose to attach a license.
