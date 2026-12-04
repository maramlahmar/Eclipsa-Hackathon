# Backend (OrbitX)

See `../docs/STRUCTURE.md` for the full P1–P6 map.

## Canonical module locations
- **P01 FireFingerprint:** `../intelligence/fire/` (canonical code) + `api/routes/p1.py`
- **P02 FireFuture:** `earth_intelligence/prediction/` + `earth_intelligence/risk/`
- **P03 Alert Brain:** `adaptive_response/` (alert_engine, dedup, state, orchestrator)
- **P04 Drone Guardian:** `uav_recon/` (feasibility, wind, battery, depot selection)
- **P05 SmartSweep:** `uav_recon/` (coverage_planner, simulator)
- **P06 Mission Autopilot:** `adaptive_response/mission_autopilot.py`

## Notes
- `earth_intelligence/detection/` and `earth_intelligence/incidents/` contain parallel/legacy placeholder code; do not treat as canonical P01.
- API entrypoint: `api/main.py` (served by `backend/main.py`).
