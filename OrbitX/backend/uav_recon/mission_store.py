"""File-backed persistence for P05 SmartSweep missions.

Storage follows the existing project data structure:
``data/03_MODULE_DATA/P05_SMARTSWEEP/runs/``

A mission is persisted as a single JSON artifact named ``mission_<MISSION_ID>.json``
(legacy plan/simulation artifacts are still accepted on read for backward compatibility).
Writes are atomic (temp file + ``os.replace``) so a partially written mission is never
returned as valid.
"""

from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

MISSIONS_RUNS_DIR = (
    Path(__file__).resolve().parents[2] / "data" / "03_MODULE_DATA" / "P05_SMARTSWEEP" / "runs"
)

MISSION_ID_PATTERN = re.compile(r"^MISSION-[A-Z0-9][A-Z0-9_-]{0,63}$")

MISSION_STATUS_PLANNED = "PLANNED"
MISSION_STATUS_SIMULATED = "SIMULATED"
MISSION_STATUS_EXECUTED = "EXECUTED"
MISSION_STATUS_ABORTED = "ABORTED"

SIMULATION_STATUS_NOT_STARTED = "NOT_STARTED"
SIMULATION_STATUS_IN_PROGRESS = "IN_PROGRESS"
SIMULATION_STATUS_COMPLETED = "COMPLETED"
SIMULATION_STATUS_ABORTED = "ABORTED"

_MISSIONS: dict[str, dict[str, Any]] = {}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def validate_mission_id(mission_id: Any) -> str:
    mid = str(mission_id or "")
    if not MISSION_ID_PATTERN.match(mid):
        raise ValueError(f"Invalid mission identifier: {mid}")
    return mid


def mission_filename(mission_id: str) -> str:
    return f"mission_{mission_id}.json"


def _candidate_paths(mission_id: str) -> list[Path]:
    return [
        MISSIONS_RUNS_DIR / f"mission_{mission_id}.json",
        MISSIONS_RUNS_DIR / f"plan_{mission_id}.json",
        MISSIONS_RUNS_DIR / f"simulation_{mission_id}.json",
    ]


def save_mission(mission: dict[str, Any]) -> str:
    mid = validate_mission_id(mission.get("mission_id"))
    MISSIONS_RUNS_DIR.mkdir(parents=True, exist_ok=True)
    path = MISSIONS_RUNS_DIR / f"mission_{mid}.json"
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(mission, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)
    _MISSIONS[mid] = mission
    return str(path)


def load_mission(mission_id: Any) -> dict[str, Any] | None:
    mid = validate_mission_id(mission_id)
    cached = _MISSIONS.get(mid)
    if cached is not None:
        return cached
    for path in _candidate_paths(mid):
        if not path.exists():
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:
            raise RuntimeError(f"Mission artifact corrupted: {path}") from exc
        if not isinstance(data, dict) or not data.get("mission_id"):
            raise RuntimeError(f"Mission artifact corrupted: {path}")
        _MISSIONS[mid] = data
        return data
    return None


def list_missions() -> list[dict[str, Any]]:
    missions: dict[str, dict[str, Any]] = {}
    for mid, mission in list(_MISSIONS.items()):
        if mission.get("mission_id"):
            missions[str(mission["mission_id"])] = mission
    if MISSIONS_RUNS_DIR.exists():
        for path in sorted(MISSIONS_RUNS_DIR.glob("mission_*.json")):
            mid = path.name[len("mission_") : -len(".json")]
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except Exception:
                continue
            if isinstance(data, dict) and data.get("mission_id"):
                missions[str(data["mission_id"])] = data
    return [missions[key] for key in sorted(missions)]


def reset_missions_cache() -> None:
    _MISSIONS.clear()
