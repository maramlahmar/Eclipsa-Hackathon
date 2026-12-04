# UAV Recon (P04 + P05)

## P04 Drone Guardian
Implements PRD §6.4: mission feasibility, wind analysis, multi-depot evaluation, and Mission Feasibility Certificate.

## P05 SmartSweep
Implements PRD §6.5: Boustrophedon coverage planning, configurable overlap, coverage metrics, and deterministic flight simulation/telemetry.

## Files

- `schemas.py` - Pydantic models (UAVProfile, Depot, MissionRequest, DepotEvaluation, MissionFeasibilityCertificate).
- `wind_model.py` - distance/bearing, headwind/crosswind/tailwind components.
- `battery_model.py` - simplified endurance/energy estimation.
- `feasibility.py` - depot evaluation, GO/CONDITIONAL/NO-GO, certificate.
- `depot_selection.py` - ranking/selection helpers.
- `engine.py` - `DroneGuardianService` loads organizer depots/wind grid and evaluates requests.

## Quick use

```python
from backend.uav_recon import DroneGuardianService, MissionRequest

svc = DroneGuardianService()
cert = svc.evaluate(MissionRequest(
    incident_id="INC-001",
    target_latitude=36.75,
    target_longitude=4.5,
    inspection_duration_min=10,
))
print(cert.selected_decision, cert.selected_depot_id)
```

## Data

Defaults to prepared organizer files:
- `data/02_PROCESSED_DATA/ORGANIZER/TRACK2_EARTHWATCH/uav_depots_normalized.json`
- `data/02_PROCESSED_DATA/ORGANIZER/TRACK2_EARTHWATCH/wind_terrain_grid_normalized.csv`

## Caveats

- Simulation only; not flight authorization.
- Crosswind limit is an explicit simulation assumption (no manufacturer-certified Atlas limit).
- Wind grid does not cover organizer depot latitudes; out-of-coverage is returned as CONDITIONAL/unknown, never silent GO.
- Energy model is simplified (time-proportional to endurance).
