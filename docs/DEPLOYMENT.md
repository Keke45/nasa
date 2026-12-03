# Deployment

The stack runs as three containers behind a single nginx-served frontend:

| Service | Container | Port | Notes |
| :--- | :--- | :--- | :--- |
| Frontend (React + nginx) | `frontend` | `8088` | Serves the SPA and proxies APIs |
| Go telemetry API | `go-backend` | `8080` | Registration, telemetry, health profiles |
| Django intelligence API | `intelligence` | `8000` | Baselines, anomalies, mission dashboard |

nginx routes `/api/*` to the Go backend and `/intelligence-api/*` to the
Django backend (`/intelligence-api/x` becomes `/api/x`), so the frontend
can keep using same-origin relative URLs.

## Prerequisites

- Docker Engine 24+
- Docker Compose v2

Rootless Docker works too, but it cannot bind ports below 1024. The
example `.env` uses `FRONTEND_PORT=8088` for that reason; set it to `80`
only when running a root/system Docker daemon.

## Quick start

```bash
cp .env.example .env
# Edit .env: set DJANGO_SECRET_KEY, AUTH_SECRET,
# INTELLIGENCE_INGEST_TOKEN, and change ADMIN_PASSWORD.
docker compose up --build -d
```

Then open:

- Dashboard: <http://localhost:8088/>
- Go health: <http://localhost:8080/api/health>
- Intelligence health: <http://localhost:8000/api/health>

Sign in with the seeded personnel account (`ADMIN_USERNAME` /
`ADMIN_PASSWORD`). The account is only created when no personnel account
exists, so changing `ADMIN_PASSWORD` later does not reset it.

Stop and remove containers:

```bash
docker compose down
```

Remove containers **and** persisted database volumes:

```bash
docker compose down -v
```

## Environment variables

See `.env.example`. Compose reads `.env` automatically.

| Variable | Used by | Default |
| :--- | :--- | :--- |
| `FRONTEND_PORT` | compose | `8088` |
| `GO_BACKEND_PORT` | compose | `8080` |
| `INTELLIGENCE_PORT` | compose | `8000` |
| `DJANGO_SECRET_KEY` | Django | insecure dev key |
| `DJANGO_DEBUG` | Django | `0` in compose |
| `DJANGO_ALLOWED_HOSTS` | Django | `localhost,127.0.0.1,intelligence` |
| `DJANGO_CORS_ALLOWED_ORIGINS` | Django | local origins |
| `DJANGO_DB_PATH` | Django | `/app/data/db.sqlite3` in compose |
| `INTELLIGENCE_INGEST_TOKEN` | Go + Django | empty (auth disabled) |
| `INTELLIGENCE_MODEL_DIR` | Django | `/app/trained_models/anomaly` |
| `AUTH_SECRET` | Go + Django | insecure dev default |
| `ADMIN_USERNAME` | Go | `admin` |
| `ADMIN_PASSWORD` | Go | `ChangeMe123!` |
| `EMAIL_BACKEND` | Django | console backend |
| `DEFAULT_FROM_EMAIL` | Django | `astra@localhost` |
| `MISSION_ALERT_EMAILS` | Django | empty (email disabled) |
| `EMAIL_HOST` / `EMAIL_PORT` | Django | `localhost` / `25` |
| `EMAIL_HOST_USER` / `EMAIL_HOST_PASSWORD` | Django | empty |
| `EMAIL_USE_TLS` / `EMAIL_USE_SSL` | Django | `0` |

When `INTELLIGENCE_INGEST_TOKEN` is non-empty, Django rejects
ingest/registration requests that do not send `X-Ingest-Token`; the Go
backend sends the same value from `INTELLIGENCE_INGEST_TOKEN`.

`AUTH_SECRET` signs the bearer tokens issued by `POST /api/auth/login`.
Both the Go API and the Django API must use the same value. On first start
the Go service seeds one personnel account from `ADMIN_USERNAME` /
`ADMIN_PASSWORD` when no personnel account exists.

Alert email is optional. In-app notifications are always persisted. Email
is sent only for `ANOMALY`/`SEVERE` alerts when `MISSION_ALERT_EMAILS` is
non-empty. The default console backend prints messages to the Django log;
to use SMTP set:

```bash
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=smtp.example.com
EMAIL_PORT=587
EMAIL_HOST_USER=astra
EMAIL_HOST_PASSWORD=change-me
EMAIL_USE_TLS=1
MISSION_ALERT_EMAILS=flight-surgeon@example.com
```

## Data ownership

- Go SQLite (`go_data` volume, `data/astronaut_health.db`) owns identity:
  users, astronauts, missions, and health profiles. It also keeps a local
  audit copy of telemetry.
- Django SQLite (`intelligence_data` volume, `db.sqlite3`) is the
  authoritative store for health readings, baselines, and analysis.
- The Go API forwards every accepted reading to Django
  (`POST /api/readings`); mission dashboards and the astronaut portal read
  from Django.
- Django also owns persistent alerts, in-app notifications, and
  per-astronaut notification preferences.

## Monitoring lifecycle

After ingest, Django recalculates the personal baseline from prior history,
trains a per-astronaut Isolation Forest model when none exists and at least
20 prior readings are available, and evaluates statistical, ML, and clinical
thresholds. Findings are persisted as alerts (`NEW`, `ACKNOWLEDGED`,
`RESOLVED`, `DISMISSED`) and can be acknowledged, resolved, or reopened.

`ANOMALY`/`SEVERE` alerts create in-app notifications and optional email.
Clinical findings are decision support only, not a diagnosis. Mission
Control and the astronaut portal poll roughly every 30 seconds for updated
analysis, alerts, and notifications.

Key Django APIs (direct paths shown; nginx exposes them under
`/intelligence-api`):

- `GET /api/alerts?status=ALL`
- `POST /api/alerts/<id>/acknowledge|resolve|reopen`
- `GET /api/notifications/<astronaut_id>`
- `POST /api/notifications/<id>/read`
- `GET|PUT /api/preferences/<astronaut_id>`

The Go API exposes `POST /api/simulator` for backdated demo telemetry
(`astronaut_id`, `scenario`, `count`, `spacing_hours`). Use
`physiological_strain` to trigger clinical and ML findings; simulated data
is not for clinical use.

## Persistence

- `go_data` volume → `/app/data` (Go SQLite database).
- `intelligence_data` volume → `/app/data` (Django SQLite database).
- `./intelligence-backend/trained_models` is mounted read-write at
  `/app/trained_models`. Django trains per-astronaut `.joblib` models
  automatically once at least 20 prior readings exist, and the models are
  git-ignored. The mount keeps auto-trained models across container
  restarts. To retrain all models manually:

```bash
cd intelligence-backend
python manage.py train_anomaly_models
```

Without a trained model the engine still runs statistical and clinical
rule-based analysis.

## Rebuilding after code changes

```bash
docker compose build
docker compose up -d
```

The Django container runs `python manage.py migrate --noinput` on every
start, so schema migrations are applied automatically.

## CI

`.github/workflows/ci.yml` runs on pushes to `master`/`main` and on pull
requests:

- Go: `go build ./...` and `go test ./...`
- Django: `manage.py check` and `manage.py test`
- Frontend: `npm ci`, `npm run lint`, `npm run build`

## Single-host / production notes

Before exposing this beyond a trusted network:

- Set a strong `DJANGO_SECRET_KEY` and `DJANGO_DEBUG=0`.
- Set a strong `AUTH_SECRET` and change `ADMIN_PASSWORD`.
- Set a non-empty `INTELLIGENCE_INGEST_TOKEN`.
- Put TLS in front of nginx (or terminate TLS at a load balancer).
- Back up the two named volumes.
- SQLite is single-writer; for multi-replica deployments migrate Django
  to PostgreSQL and the Go store to a shared database.
