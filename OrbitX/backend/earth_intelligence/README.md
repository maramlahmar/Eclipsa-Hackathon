# Earth Intelligence (P02/P03 support)

This folder contains P02/P03-related backend code.

## Main (real/useful now)
- `prediction/spread.py` — P02 rule-based 1/3/6h spread scenarios
- `prediction/weather.py` — weather helpers
- `risk/geofencing.py` — geofence intersection (used by P03)
- `risk/eti.py` — ETA/impact helpers

## Parallel/placeholder areas (review before extending)
- `detection/`, `incidents/`, `engine.py` — overlap with P01 naming but are not the canonical P01 pipeline.

**Canonical P01 implementation is:** `intelligence/fire/` (see `docs/STRUCTURE.md`).
