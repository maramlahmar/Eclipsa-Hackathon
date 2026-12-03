# EARTHWATCH AI — PDF-aligned repository

This repository structure is aligned to the two uploaded updated task packs.

## Pair 1 — Satellite Intelligence & Fire Prediction
- `backend/earth_intelligence/`: data, detection, incidents, prediction, risk and engine.
- NASA FIRMS ingestion, NASA EONET context, and Copernicus feasibility are assigned to the appropriate Pair 1 student.
- Supplied datasets remain the offline baseline; external APIs are optional enrichments.

## Pair 2 — UAV Reconnaissance, Adaptive Response & Platform Integration
- `backend/uav_recon/`: depot selection, wind, battery, feasibility, coverage and simulation.
- `backend/adaptive_response/`: event processing, alerts, deduplication, crisis injection, orchestration and state.
- `backend/api/`: FastAPI routes, schemas and WebSocket endpoint.
- `frontend/`: one shared React + TypeScript + Vite platform; Pair 2 leads assembly and Pair 1 contributes its layers/components.

## Shared conventions
- GeoJSON API coordinates: [longitude, latitude].
- Timestamps: UTC; every measurement has explicit units.
- Label historical, live, contextual and simulated data separately.
- API credentials stay in backend environment variables.
- Full demo must run offline from supplied data.
- UAV movement and telemetry are simulated, not real hardware control.
- Prediction and risk outputs must state assumptions and limitations.

This is a scaffold, not a completed implementation. Implement and test each module before claiming it is done.
