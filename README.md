# 🚀 Autonomous Astronaut Health Intelligence System

A real-time, full-stack health telemetry ingestion and anomaly intelligence platform designed to monitor astronaut vital signs and mission readiness autonomously.

---

## 📋 Overview

Space missions demand continuous, low-latency oversight of crew health without relying solely on manual check-ins. The **Autonomous Astronaut Health Intelligence System** ingests live biometric telemetry, evaluates physiological baselines, detects anomalies using machine learning models, and presents actionable status indicators on a unified mission control dashboard.

---

## 🏗️ System Architecture

The platform integrates three core services working together seamlessly:

1. **Core Telemetry & Registration API (`backend/`)**
   - **Language & Framework:** Go (`net/http` standard library router with CORS middleware)
   - **Database:** SQLite (`data/astronaut_health.db`) for identity, registration, and a local telemetry audit copy
   - **Responsibilities:** Health checks (`/api/health`), login (`/api/auth/login`), telemetry ingestion (`/api/telemetry`), astronaut registration (`/api/astronauts`), a backdated telemetry simulator (`/api/simulator`), and forwarding readings to the intelligence engine.

2. **Intelligence & Anomaly Engine (`intelligence-backend/`)**
   - **Language & Framework:** Python (Django / REST API)
   - **Capabilities:** Automatic baseline recalculation, per-astronaut ML anomaly models, clinical threshold checks, persistent alert lifecycle, in-app notifications, notification preferences, and statistical trend prediction.

3. **Mission Control Dashboard (`frontend/`)**
   - **Stack:** React, Vite, and Tailwind CSS
   - **Responsibilities:** Real-time visualization of astronaut vitals, telemetry status alerts, and crew onboarding.

### Authentication and data ownership

- **Identity:** The Go service owns `users`, `astronauts`, `missions`, and
  `health_profiles`. `POST /api/auth/login` returns an HMAC-SHA256 bearer
  token (signed with `AUTH_SECRET`) containing the user's role and, for crew,
  their astronaut ID.
- **Shared verification:** The Django intelligence engine verifies the same
  token with `AUTH_SECRET`, so personnel and astronaut sessions work across
  both APIs. Both services must use the same secret.
- **Readings:** Django owns authoritative health readings, baselines, and
  analysis. The Go service writes readings to Django via `POST /api/readings`
  and keeps only a local audit copy.
- **Roles:** `PERSONNEL` can manage astronauts, view all crew data, and use
  mission control. `ASTRONAUT` accounts can only read and submit their own
  health data.
- On first start, a personnel account is seeded from `ADMIN_USERNAME` /
  `ADMIN_PASSWORD` if no personnel account exists yet.

### Monitoring workflow

- Each accepted reading is forwarded to Django. Django recalculates the
  personal baseline from history, trains a per-astronaut Isolation Forest
  model when none exists and at least 20 prior readings are available, then
  runs statistical, ML, and clinical-threshold evaluation.
- Findings become persistent alerts with the lifecycle `NEW` →
  `ACKNOWLEDGED` → `RESOLVED` (resolved alerts can be reopened). Clinical
  findings use hard safety thresholds; all output is decision support, not a
  diagnosis.
- `ANOMALY` and `SEVERE` alerts create in-app notifications for the
  astronaut and optional email to `MISSION_ALERT_EMAILS`. The per-astronaut
  `health_alerts` preference controls in-app delivery; mission email
  recipients are configured separately.
- Mission Control and the astronaut portal poll for updates about every 30
  seconds. The Telemetry Submission screen can generate backdated history
  through `POST /api/simulator` (`scenario`: `normal` or
  `physiological_strain`, `count` 1–120, `spacing_hours` 1–168).

Key Django endpoints (proxied by the frontend under `/intelligence-api`):

| Endpoint | Purpose |
| :--- | :--- |
| `GET /api/alerts?status=ALL` | List persisted alerts |
| `POST /api/alerts/<id>/acknowledge` | Acknowledge an alert |
| `POST /api/alerts/<id>/resolve` | Resolve an alert with an optional note |
| `POST /api/alerts/<id>/reopen` | Reopen a resolved/dismissed alert |
| `GET /api/notifications/<astronaut_id>` | List in-app notifications |
| `POST /api/notifications/<id>/read` | Mark a notification read |
| `GET/PUT /api/preferences/<astronaut_id>` | Read or update notification preferences |

---

## 🛠️ Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Backend API** | Go, SQLite |
| **Intelligence Service** | Python, Django, Scikit-Learn / Statistical ML |
| **Frontend UI** | React, Vite, Tailwind CSS |
| **Version Control** | Git & GitHub |

---

## 🚀 Getting Started

### Prerequisites
- **Go** (1.26+)
- **Node.js & npm** (20+)
- **Python** (3.14+)

### 1. Start the Go Telemetry Backend
```bash
cd backend
go mod tidy
go run main.go
```
Runs on `http://localhost:8080`.

### 2. Start the Intelligence Engine
```bash
cd intelligence-backend
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver 8000
```
Runs on `http://localhost:8000`.

### 3. Start the Frontend
```bash
cd frontend
npm install
npm run dev
```
Runs on `http://localhost:5173`. Vite proxies `/api` to the Go backend and
`/intelligence-api` to the intelligence engine.

## Run Everything with Docker

Docker Compose builds and runs all three services behind one nginx-served
frontend:

```bash
cp .env.example .env
# Edit .env: set DJANGO_SECRET_KEY, AUTH_SECRET, INTELLIGENCE_INGEST_TOKEN,
# and change ADMIN_PASSWORD.
docker compose up --build -d
```

Open `http://localhost:8088` and sign in with the seeded personnel account
(`ADMIN_USERNAME` / `ADMIN_PASSWORD`). See
[docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for environment variables,
persistence, model training, and production notes.

## Environment Variables

| Variable | Service | Purpose |
| :--- | :--- | :--- |
| `DJANGO_SECRET_KEY` | Intelligence | Django secret key |
| `DJANGO_DEBUG` | Intelligence | `1` enables debug, `0` disables |
| `DJANGO_ALLOWED_HOSTS` | Intelligence | Comma-separated allowed hosts |
| `DJANGO_CORS_ALLOWED_ORIGINS` | Intelligence | Comma-separated allowed origins |
| `DJANGO_DB_PATH` | Intelligence | SQLite database path |
| `INTELLIGENCE_INGEST_TOKEN` | Go + Intelligence | Shared ingest auth token |
| `INTELLIGENCE_BASE_URL` | Go | Intelligence engine base URL |
| `INTELLIGENCE_MODEL_DIR` | Intelligence | Directory of trained models |
| `AUTH_SECRET` | Go + Intelligence | Shared HMAC bearer-token secret |
| `ADMIN_USERNAME` | Go | First personnel username (seeded once) |
| `ADMIN_PASSWORD` | Go | First personnel password (seeded once) |
| `EMAIL_BACKEND` | Intelligence | Django email backend (console by default) |
| `DEFAULT_FROM_EMAIL` | Intelligence | Sender for alert email |
| `MISSION_ALERT_EMAILS` | Intelligence | Comma-separated alert email recipients |
| `EMAIL_HOST` / `EMAIL_PORT` | Intelligence | SMTP server used by the SMTP backend |
| `EMAIL_HOST_USER` / `EMAIL_HOST_PASSWORD` | Intelligence | Optional SMTP credentials |
| `EMAIL_USE_TLS` / `EMAIL_USE_SSL` | Intelligence | Enable SMTP TLS or SSL |

## CI

`.github/workflows/ci.yml` runs on pushes to `master`/`main` and on pull
requests: Go build and tests, Django checks and tests, and frontend lint
and build.
