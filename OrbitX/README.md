# VIGIFEU DZ

VIGIFEU DZ is a wildfire monitoring and decision-support prototype for Algeria. It combines satellite incident detection, forecast/risk analysis, UAV mission feasibility/simulation, alerting, and authority-coordination workflows in one web platform.

> **Safety / honesty:** UAV movement and telemetry are **simulated** (no real drone control). Prediction/risk outputs are decision-support only and must be interpreted with stated assumptions/limitations. Public warning broadcast is blocked when no real provider is configured.

## Modules (P1–P6)

- **P1 FireFingerprint (Earth Intelligence):** FIRMS-based candidate incident detection/clustering and prioritization.
- **P2 FireFuture:** spread/risk forecast and geofence exposure context (real data provenance).
- **P3 AlertBrain:** alert generation, deduplication, event history, and public-warning workflow (human approval required).
- **P4 DroneGuardian:** UAV feasibility (wind/endurance/range/reserve) using organizer data/specs.
- **P5 SmartSweep:** mission/coverage planning and simulation.
- **P6 MissionAutopilot:** mission adaptation decisions (CONTINUE / ADAPT / ABORT) based on real P4/P5 context.

## Tech stack

**Frontend**
- React + TypeScript + Vite
- Leaflet / React-Leaflet (map)
- Lucide React (icons)

**Backend**
- Python + FastAPI
- Uvicorn
- Pydantic
- SQLite (P3 alerts/warnings persistence)

**Data**
- Organizer/processed CSV/JSON/GeoJSON datasets under `data/`
- FIRMS detections, weather/wind datasets (including organizer wind grid), UAV/depot specs

## Repository structure

```text
OrbitX/
  backend/                 # FastAPI app, P1-P6 APIs/services
  frontend/                # React + Vite web app
  data/                    # Raw/processed/module data
  docs/                    # Screenshots and documentation
  tests/                   # Backend tests
```

## Run locally

### 1) Backend (FastAPI)

From `OrbitX/`:

```bash
python -m uvicorn backend.main:app --reload --port 8000
```

API base URL: `http://localhost:8000`

### 2) Frontend (Vite)

From `OrbitX/frontend/`:

```bash
npm install
npm run dev
```

Frontend dev URL (Vite default): `http://localhost:5173`

The frontend uses `VITE_API_BASE_URL` (defaults to `http://localhost:8000`).

## Build / checks

Frontend (`OrbitX/frontend/`):

```bash
npx tsc --noEmit
npm run build
```

Backend tests (`OrbitX/`):

```bash
python -m pytest tests/api tests/uav_recon -q
```

## Hosting note

- **Vercel** can host the frontend (`OrbitX/frontend`).
- The **backend must be hosted separately** (e.g. Render/Railway/Fly) because it serves APIs and reads/writes local project data/SQLite.
- Set frontend env var: `VITE_API_BASE_URL=https://<your-backend-url>`.

## Data & integration rules

- Use real processed/organizer data where available; label simulations clearly.
- Preserve provenance (source, timestamp, coordinates) in backend/audit records.
- Do not claim real SMS/public warning delivery without a configured provider.
- Do not claim real UAV telemetry/control.
