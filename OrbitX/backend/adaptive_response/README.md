# Adaptive Response (P03 + P06)

This folder contains backend modules for:

## P03 — Alert Brain
- `alert_engine.py` — rule-based alert triggers (NEW/ESCALATION/EXPANSION/THREAT/URGENT)
- `deduplication.py` — dedup helpers
- `event_processor.py` — event processing
- `state_manager.py` — incident/alert state handling
- `orchestrator.py` — coordination/orchestration
- `crisis_injection.py` — demo/crisis injection helpers

## P06 — Mission Autopilot
- `mission_autopilot.py` — rule-based reassessment/adaptation (calls P04/P05)
- `schemas.py` — shared P03/P06 schemas

See `docs/STRUCTURE.md` for the full P1–P6 map.
