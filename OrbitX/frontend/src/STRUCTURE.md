# Frontend Structure (P1–P6)

## Entry
- `main.tsx` — app bootstrap
- `app/App.tsx` — main shell/routing/state
- `services/api.ts` — backend API client (`VITE_API_BASE_URL`, default `http://localhost:8000`)

## PRD page mapping
- **Overview / EOC dashboard:** `features/overview/`
- **Map:** `features/map/` + `components/map/`
- **P1 FireFingerprint (detections/incidents):** `features/satellite/DetectionsPage.tsx`, `features/incidents/` (`ClustersPage`, `scenarioData`)
- **P2 FireFuture (spread):** `features/forecasts/SpreadPage.tsx` (wired to `/api/p2/forecast/{id}`)
- **P3 Alert Brain:** `features/alerts/PrioritiesPage.tsx`, `components/alerts/`
- **P4 Drone Guardian:** `features/uav/MissionsPage.tsx` (P04 tab, wired to `/api/p4/evaluate`)
- **P5 SmartSweep:** `features/uav/MissionsPage.tsx` (P05 tab, wired to `/api/p5/plan`)
- **P6 Mission Autopilot:** `features/uav/MissionsPage.tsx` (P06 tab, wired to `/api/p6/assess`) + `features/simulator/`
- **Authority workflow (PRD handoff concept):** `features/response/AuthorityPage.tsx`

## Data source rule
- Prefer backend/processed-data APIs (`/api/data/*`, `/api/p1..p6/*`).
- `features/incidents/scenarioData.ts` is demo fallback/static scenario data; replace progressively with API contracts.
