# OrbitX Folder Structure (P1–P6 Map)

This file clarifies where each module lives after merges. **Do not move files blindly**: P1/P2/P3 teammates used different conventions.

## 1) High-level layout

```text
OrbitX/
  backend/        # FastAPI backend + P2-P6 backend code
  intelligence/   # P1 pipeline + data ingestion utilities
  data/           # raw / processed / module outputs / docs
  frontend/       # React EOC dashboard
  scripts/        # runnable CLI scripts
  tests/          # pytest tests
  docs/           # project docs
```

## 2) Where each P module is

### P01 — FireFingerprint (thermal anomaly investigation)
- **Main implementation (real):** `intelligence/fire/`
  - `loader.py`, `organizer.py` — ingest/validate FIRMS
  - `clustering.py` — DBSCAN/Haversine spatial clustering (candidate groupings)
  - `temporal.py` — temporal persistence/evolution
  - `investigation.py` — 4 hypotheses (H1 wildfire, H2 ag burn, H3 industrial heat, H4 isolated anomaly) with evidence
  - `scoring.py` — explainable heuristic scoring/triage (not probability)
  - `service.py`, `storage.py`, `schemas.py`, `settings.py`
  - `tests/` — P01 unit tests
- **Scripts:** `scripts/run_p01_dbscan_sensitivity.py`, `run_p01_temporal_persistence.py`, `run_p01_hypothesis_investigation.py`, `run_p01_explainable_scoring.py`, `validate_p01_thermal.py`
- **Module outputs/data:** `data/03_MODULE_DATA/P01_FIREFINGERPRINT/experiments/`
- **API wiring (current):** `backend/api/routes/p1.py` (lightweight; serves processed detections / needs full P01 service contract)

> Note: There is also `backend/earth_intelligence/detection|incidents` (older/parallel placeholder structure). Canonical P01 logic is `intelligence/fire/`.

### P02 — FireFuture (spread prediction / threatened area)
- **Main implementation:** `backend/earth_intelligence/prediction/spread.py` (1/3/6h rule-based spread), `prediction/weather.py`
- **Geofence intersection support:** `backend/earth_intelligence/risk/geofencing.py`, `risk/eti.py`
- **API wiring:** `backend/api/routes/p2.py` (calls real spread model)
- **Module outputs/data:** `data/03_MODULE_DATA/P02_FIREFUTURE/`

### P03 — Alert Brain (event-driven alerts)
- **Main implementation:** `backend/adaptive_response/`
  - `alert_engine.py` — 5 triggers (NEW/ESCALATION/EXPANSION/THREAT/URGENT)
  - `deduplication.py`, `event_processor.py`, `state_manager.py`, `orchestrator.py`, `crisis_injection.py`
  - `schemas.py`
- **API wiring:** `backend/api/routes/p3.py` (uses real spread + geofence intersection; full stateful alert pipeline still to wire)
- **Related data:** geofences in `data/02_PROCESSED_DATA/ORGANIZER/TRACK2_EARTHWATCH/`

### P04 — Drone Guardian (UAV feasibility)
- **Main implementation:** `backend/uav_recon/`
  - `feasibility.py`, `depot_selection.py`, `wind_model.py`, `battery_model.py`, `engine.py`, `schemas.py`
- **Tests:** `tests/uav_recon/test_p04_feasibility.py`
- **API wiring:** `backend/api/routes/p4.py` (real)
- **Module outputs/data:** `data/03_MODULE_DATA/P04_DRONE_GUARDIAN/`

### P05 — SmartSweep (coverage + simulation)
- **Main implementation:** `backend/uav_recon/`
  - `coverage_planner.py`, `simulator.py`, `engine.py`, `schemas.py`
- **Tests:** `tests/uav_recon/test_p05_smartsweep.py`
- **API wiring:** `backend/api/routes/p5.py` (real; WS streaming still TODO)
- **Module outputs/data:** `data/03_MODULE_DATA/P05_SMARTSWEEP/`

### P06 — Mission Autopilot (adaptation)
- **Main implementation:** `backend/adaptive_response/mission_autopilot.py` (+ `schemas.py`)
- **Depends on:** P04/P05 (`backend/uav_recon`)
- **Tests:** `tests/adaptive_response/test_p06_autopilot.py`
- **API wiring:** `backend/api/routes/p6.py` (real)

## 3) Data map (`data/`)
- `01_RAW_DATA/` — immutable raw inputs (FIRMS, ERA5, Geofabrik, organizer, etc.). Large raw files gitignored.
- `02_PROCESSED_DATA/` — cleaned/normalized data to use in code (team-ready).
  - `ORGANIZER/TRACK2_EARTHWATCH/` — FIRMS/EONET/geofences/depots/wind-terrain normalized.
  - `WEATHER/ERA5/`, `SATELLITE/NASA_FIRMS/`, `GEOSPATIAL/GEOFABRIK/` etc.
- `03_MODULE_DATA/` — module-specific experiment/output artifacts (P01..P05 folders).
- `04_DOCUMENTATION/` — data contracts, readiness, guide, quality reports.

## 4) API map (`backend/api/`)
- `main.py` — FastAPI app (`/health`, `/docs`, includes routers)
- `routes/data.py` — serves processed data (depots/geofences/firms/eonet/status)
- `routes/p1.py`..`routes/p6.py` — module endpoints
- `routes/websocket.py` — placeholder (telemetry WS TODO)

## 5) Known cleanup targets (next steps)
- Unify module homes (P1 is in `intelligence/fire`, others in `backend/*`).
- Remove/replace placeholder duplicates in `backend/earth_intelligence/detection|incidents` when P1 API is wired.
- Separate P3 and P6 inside `adaptive_response` (or keep but document clearly).
- Separate P4 and P5 inside `uav_recon` (or keep but document clearly).
- Add `__pycache__/` cleanup and ensure no generated caches are tracked.
- Standardize tests/scripts naming by module.
