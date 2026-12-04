# VIGIFEU DZ - PRD Implementation Status (Demo)

## Data (processed/cleaned, no raw as input)
- Source of truth: `data/02_PROCESSED_DATA/` (FIRMS CSV, geofences GeoJSON, depots JSON, wind/terrain grid CSV, EONET curated JSON)
- Runtime artifacts (gitignored): `data/03_MODULE_DATA/P01_*/runs`, `P02_*/runs`, `P03_ALERTBRAIN/*.sqlite`, `P04_*/runs`, `P05_*/runs`, `P06_*/runs`

## P1 FireFingerprint (canonical: `intelligence/fire/`)
- On-demand full pipeline: clustering -> temporal association -> 4-hypothesis investigation -> explainable scoring/prioritization
- Endpoints: `GET /api/p1/status`, `GET /api/p1/candidates`, `POST /api/p1/run`, `GET /api/p1/incidents`, `GET /api/p1/latest`, `GET /api/p1/investigation/summary`, `GET /api/p1/priorities`, `GET /api/p1/hypotheses`
- UI: Incidents page runs P1 and shows cluster incidents; Overview runs chain

## P2 FireFuture
- Rule-based spread model (1/3/6h) with nearest processed wind/terrain grid lookup (fallback explicit)
- Geofence intersection + defensible ETI (coarse horizon interval); undetermined when no defensible intersection
- Endpoints: `GET /api/p2/forecast/{incident_id}`, `POST /api/p2/forecast-from-p1`
- Artifacts persisted to `data/03_MODULE_DATA/P02_FIREFUTURE/runs/`
- UI: Spread page runs P2 / P1->P2 batch

## P3 AlertBrain
- Real engine: `adaptive_response` state manager + dedup + alert rules
- Triggers supported: NEW/ESCALATION/EXPANSION/THREAT/URGENT (URGENT only with defensible bounded ETI)
- Endpoints: `GET /api/p3/alerts`, `GET /api/p3/history`, `POST /api/p3/evaluate`, `POST /api/p3/evaluate-from-p1`, `POST /api/p3/simulate-progression`
- UI: Alert Center loads real alerts, can run P1->P3 evaluation

## P4 Drone Guardian
- Real feasibility/safety gate with processed depots + wind grid coverage
- Endpoints: `POST /api/p4/evaluate`, `GET /api/p4/depots`, `GET /api/p4/latest`
- Decision records persisted to `data/03_MODULE_DATA/P04_DRONEGUARDIAN/runs/`
- UI: Missions page P04 tab

## P5 SmartSweep
- Coverage planning + simulation + mission lifecycle (PLANNED/SIMULATING/COMPLETED/ABORTED)
- Endpoints: `POST /api/p5/plan`, `POST /api/p5/simulate`, `GET /api/p5/missions`, `GET /api/p5/missions/{id}`, `POST /api/p5/missions/{id}/abort`
- WS telemetry: `/api/ws/p5/telemetry` (includes mission_id)
- Artifacts persisted to `data/03_MODULE_DATA/P05_SMARTSWEEP/runs/`
- UI: Missions page P05 tab + simulator telemetry

## P6 Mission Autopilot
- Material-change detection + P4 reassessment + P5 replan (rule-based, conservative)
- Endpoints: `POST /api/p6/assess`, `GET /api/p6/latest`
- Artifacts persisted to `data/03_MODULE_DATA/P06_MISSIONAUTOPILOT/runs/`
- UI: Missions page P06 tab

## Frontend / Integration
- One frontend (Vite/React) + backend (FastAPI) separated
- API client: `frontend/src/services/api.ts` (`VITE_API_BASE_URL`)
- Processed data pages: Overview/Map/Detections/Alerts/Spread/Missions wired to APIs with fallback
- Role guard (demo): operator/supervisor/admin; authority actions restricted to supervisor/admin

## Verification
- Smoke test: `python scripts/smoke_api.py`
- Runbook: `docs/RUN.md`
- Structure: `docs/STRUCTURE.md`
