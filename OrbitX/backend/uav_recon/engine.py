"""P04 Drone Guardian engine: mission feasibility and safety assessment."""

from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path

from .depot_selection import mission_certificate, rank_depots
from .schemas import (
    Decision,
    Depot,
    MissionFeasibilityCertificate,
    MissionRequest,
    WindCoverageStatus,
    WindSample,
)

DATA_ROOT = Path(__file__).resolve().parents[2] / "data"
DEFAULT_DEPOTS_PATH = (
    DATA_ROOT / "02_PROCESSED_DATA/ORGANIZER/TRACK2_EARTHWATCH/uav_depots_normalized.json"
)
DEFAULT_WIND_GRID_PATH = (
    DATA_ROOT / "02_PROCESSED_DATA/ORGANIZER/TRACK2_EARTHWATCH/wind_terrain_grid_normalized.csv"
)


def _parse_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    v = value.strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(v)
    except Exception:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class DroneGuardianService:
    """Evaluate UAV mission feasibility for P04."""

    def __init__(
        self,
        depots_path: Path | None = None,
        wind_grid_path: Path | None = None,
    ) -> None:
        self.depots_path = depots_path or DEFAULT_DEPOTS_PATH
        self.wind_grid_path = wind_grid_path or DEFAULT_WIND_GRID_PATH
        self._wind_rows: list[dict] | None = None

    def load_depots(self) -> list[Depot]:
        if not self.depots_path.exists():
            return []
        with self.depots_path.open(encoding="utf-8") as f:
            data = json.load(f)
        depots = data.get("depots", data) if isinstance(data, dict) else data
        result: list[Depot] = []
        for item in depots:
            try:
                result.append(Depot.model_validate(item))
            except Exception:
                continue
        return result

    def _load_wind_rows(self) -> list[dict]:
        if self._wind_rows is not None:
            return self._wind_rows
        if not self.wind_grid_path.exists():
            self._wind_rows = []
            return self._wind_rows
        rows: list[dict] = []
        with self.wind_grid_path.open(newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                try:
                    rows.append(
                        {
                            "latitude": float(row["latitude"]),
                            "longitude": float(row["longitude"]),
                            "timestamp_utc": row.get("timestamp_utc") or None,
                            "wind_speed_kmh": float(row["wind_speed_kmh"]) if row.get("wind_speed_kmh") else None,
                            "wind_bearing_deg": float(row["wind_bearing_deg"]) if row.get("wind_bearing_deg") else None,
                        }
                    )
                except Exception:
                    continue
        self._wind_rows = rows
        return rows

    def sample_wind(self, lat: float, lon: float, timestamp_utc: str | None = None) -> WindSample:
        rows = self._load_wind_rows()
        if not rows:
            return WindSample(
                coverage_status=WindCoverageStatus.MISSING,
                source=str(self.wind_grid_path),
                note="Wind grid not available.",
            )

        lats = [r["latitude"] for r in rows]
        lons = [r["longitude"] for r in rows]
        min_lat, max_lat = min(lats), max(lats)
        min_lon, max_lon = min(lons), max(lons)
        if not (min_lat <= lat <= max_lat and min_lon <= lon <= max_lon):
            return WindSample(
                coverage_status=WindCoverageStatus.OUT_OF_COVERAGE,
                source=str(self.wind_grid_path),
                note=(
                    f"Requested point ({lat:.5f},{lon:.5f}) outside wind grid bbox "
                    f"lat[{min_lat},{max_lat}] lon[{min_lon},{max_lon}]."
                ),
            )

        target_dt = _parse_dt(timestamp_utc)
        candidates = rows
        if target_dt is not None:
            # pick rows with nearest timestamp, then nearest location
            ts_rows = []
            for r in rows:
                dt = _parse_dt(r.get("timestamp_utc"))
                if dt is not None:
                    ts_rows.append((abs((dt - target_dt).total_seconds()), r))
            if ts_rows:
                min_ts = min(t for t, _ in ts_rows)
                candidates = [r for t, r in ts_rows if t == min_ts]

        # nearest by simple euclidean in degrees (small grid, sufficient)
        best = min(candidates, key=lambda r: (r["latitude"] - lat) ** 2 + (r["longitude"] - lon) ** 2)
        return WindSample(
            wind_speed_kmh=best["wind_speed_kmh"],
            wind_bearing_deg=best["wind_bearing_deg"],
            timestamp_utc=best.get("timestamp_utc"),
            source=str(self.wind_grid_path),
            coverage_status=WindCoverageStatus.OK,
            note="Sampled from nearest organizer wind/terrain grid cell.",
        )

    def evaluate(self, request: MissionRequest) -> MissionFeasibilityCertificate:
        depots = request.depots or self.load_depots()
        wind = request.wind
        if wind is None:
            wind = self.sample_wind(
                request.target_latitude,
                request.target_longitude,
                request.wind_timestamp_utc,
            )
        req = request.model_copy(update={"wind": wind, "depots": depots})
        cert = mission_certificate(req, depots)
        # If wind was missing/out of coverage, ensure decision is not GO.
        if wind.coverage_status != WindCoverageStatus.OK and cert.selected_decision == Decision.GO:
            # should not happen, but guard
            cert = cert.model_copy(update={"selected_decision": Decision.CONDITIONAL})
        return cert

    def rank(self, request: MissionRequest):
        depots = request.depots or self.load_depots()
        wind = request.wind or self.sample_wind(
            request.target_latitude, request.target_longitude, request.wind_timestamp_utc
        )
        req = request.model_copy(update={"wind": wind, "depots": depots})
        return rank_depots(req, depots)

from .coverage_planner import plan_coverage
from .schemas import CoveragePlan, CoverageRequest, SimulationResult
from .simulator import simulate_flight


class SmartSweepService:
    """P05 coverage planning and deterministic simulation."""

    def plan(self, request: CoverageRequest) -> CoveragePlan:
        return plan_coverage(request)

    def simulate(self, plan: CoveragePlan, cruise_speed_kmh: float = 65.0, tick_s: float = 1.0, max_battery_min: float = 55.0, start_battery_pct: float = 100.0) -> SimulationResult:
        return simulate_flight(plan, cruise_speed_kmh=cruise_speed_kmh, tick_s=tick_s, max_battery_min=max_battery_min, start_battery_pct=start_battery_pct)
