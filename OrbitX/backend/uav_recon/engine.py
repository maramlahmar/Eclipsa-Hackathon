"""P04 Drone Guardian engine: mission feasibility and safety assessment."""

from __future__ import annotations

import asyncio
import csv
import json
import math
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
NASA_POWER_NORMALIZED_DIR = DATA_ROOT / "02_PROCESSED_DATA" / "WEATHER" / "HISTORICAL"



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
                            "grid_id": row.get("grid_id") or None,
                            "source_file": row.get("source_file") or None,
                            "source_row_number": row.get("source_row_number") or None,
                        }
                    )
                except Exception:
                    continue
        self._wind_rows = rows
        return rows

    def _sample_wind_nasa_power(self, lat: float, lon: float, timestamp_utc: str | None = None) -> WindSample | None:
        """Try real NASA POWER historical hourly data (intelligence/weather module).

        Uses locally stored normalized NASA POWER JSON when available; otherwise
        attempts retrieval via intelligence.weather service (network). Returns None
        when no real observation is available. Never fabricates values.
        """
        target_dt = _parse_dt(timestamp_utc)
        # 1) local normalized files (real retrieved data)
        local = self._sample_wind_nasa_power_local(lat, lon, target_dt)
        if local is not None:
            return local
        # 2) live retrieval via intelligence/weather (real NASA POWER API)
        if target_dt is None:
            return None
        try:
            from intelligence.weather import NasaPowerWeatherService
            from intelligence.weather.settings import NasaPowerConfig
            svc = NasaPowerWeatherService(config=NasaPowerConfig.from_env())
            day = target_dt.date()
            series = asyncio.run(svc.get_hourly_weather(latitude=lat, longitude=lon, start=day, end=day, persist=True))
            return self._wind_from_nasa_series(series, lat, lon, target_dt, source_override=str(getattr(series, 'processed_output_reference', None) or getattr(series, 'raw_response_reference', None) or 'NASA_POWER_API'))
        except Exception as e:
            return WindSample(
                coverage_status=WindCoverageStatus.MISSING,
                source="intelligence.weather (NASA POWER)",
                note=f"NASA POWER retrieval unavailable: {type(e).__name__}. No fabricated wind used.",
            )

    def _sample_wind_nasa_power_local(self, lat: float, lon: float, target_dt: datetime | None) -> WindSample | None:
        if not NASA_POWER_NORMALIZED_DIR.exists():
            return None
        best = None
        best_score = None
        for path in NASA_POWER_NORMALIZED_DIR.glob("nasa_power_hourly_normalized_*.json"):
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
            except Exception:
                continue
            coords = payload.get("coordinates") or {}
            plat = coords.get("latitude"); plon = coords.get("longitude")
            if plat is None or plon is None:
                continue
            # coordinate match (same point request)
            if abs(float(plat) - lat) > 0.25 or abs(float(plon) - lon) > 0.25:
                continue
            sample = self._wind_from_nasa_payload(payload, lat, lon, target_dt, source_override=str(path))
            if sample is None or sample.coverage_status != WindCoverageStatus.OK:
                continue
            # prefer exact/nearest timestamp distance
            dt = _parse_dt(sample.timestamp_utc)
            tdist = abs((dt - target_dt).total_seconds()) if (dt and target_dt) else 0
            cdist = (float(plat) - lat) ** 2 + (float(plon) - lon) ** 2
            score = (tdist, cdist)
            if best_score is None or score < best_score:
                best_score = score
                best = sample
        return best

    def _wind_from_nasa_payload(self, payload: dict, lat: float, lon: float, target_dt: datetime | None, source_override: str) -> WindSample | None:
        obs = payload.get("observations") or []
        if not obs:
            return None
        chosen = None
        if target_dt is not None:
            best = None
            for o in obs:
                dt = _parse_dt(o.get("timestamp_utc"))
                if dt is None:
                    continue
                dist = abs((dt - target_dt).total_seconds())
                if best is None or dist < best[0]:
                    best = (dist, o, dt)
            if best is not None:
                chosen = best[1]
        else:
            chosen = obs[-1]
        if not chosen:
            return None
        ws_ms = chosen.get("wind_speed_ms")
        wd = chosen.get("wind_direction_degrees")
        if ws_ms is None or wd is None:
            return WindSample(
                coverage_status=WindCoverageStatus.MISSING,
                source=source_override,
                timestamp_utc=chosen.get("timestamp_utc"),
                note="NASA POWER observation present but wind speed/direction missing (null). No fabricated wind used.",
            )
        return WindSample(
            wind_speed_kmh=round(float(ws_ms) * 3.6, 3),
            wind_bearing_deg=float(wd),
            timestamp_utc=chosen.get("timestamp_utc"),
            source=source_override,
            coverage_status=WindCoverageStatus.OK,
            note="NASA POWER historical hourly estimate (WS10M/WD10M, 10m, meteorological from-direction); converted m/s->km/h. Not forecast/live station.",
        )

    def _wind_from_nasa_series(self, series, lat: float, lon: float, target_dt: datetime | None, source_override: str) -> WindSample | None:
        try:
            payload = series.model_dump() if hasattr(series, 'model_dump') else series.dict()
        except Exception:
            payload = {}
        payload.setdefault('coordinates', {'latitude': lat, 'longitude': lon})
        return self._wind_from_nasa_payload(payload, lat, lon, target_dt, source_override)

    def _haversine_km(self, lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        R = 6371.0088
        p1, p2 = math.radians(lat1), math.radians(lat2)
        dphi = math.radians(lat2 - lat1)
        dl = math.radians(lon2 - lon1)
        a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
        return 2 * R * math.asin(math.sqrt(a))

    def sample_wind(self, lat: float, lon: float, timestamp_utc: str | None = None) -> WindSample:
        rows = self._load_wind_rows()
        if rows:
            # Primary source: organizer wind/terrain grid. Always use nearest cell and disclose distance.
            # Do NOT silently substitute NASA POWER when organizer grid is available.
            target_dt = _parse_dt(timestamp_utc)
            # 1) nearest spatial cell (by haversine)
            nearest_dist = min(self._haversine_km(lat, lon, r["latitude"], r["longitude"]) for r in rows)
            # include same-location rows (grid cell may have multiple timestamps)
            loc_candidates = [r for r in rows if abs(self._haversine_km(lat, lon, r["latitude"], r["longitude"]) - nearest_dist) <= 0.01]
            candidates = loc_candidates or rows
            # 2) nearest timestamp within that cell
            if target_dt is not None:
                ts_rows = []
                for r in candidates:
                    dt = _parse_dt(r.get("timestamp_utc"))
                    if dt is not None:
                        ts_rows.append((abs((dt - target_dt).total_seconds()), r))
                if ts_rows:
                    min_ts = min(t for t, _ in ts_rows)
                    candidates = [r for t, r in ts_rows if t == min_ts] or candidates
            best = min(candidates, key=lambda r: self._haversine_km(lat, lon, r["latitude"], r["longitude"]))
            dist_km = self._haversine_km(lat, lon, best["latitude"], best["longitude"])
            # Coverage is based on nearest organizer cell availability; distance is disclosed.
            status = WindCoverageStatus.OK if dist_km <= 250.0 else WindCoverageStatus.OUT_OF_COVERAGE
            note = (
                f"Organizer wind/terrain grid (primary). Nearest cell {best.get('grid_id')} "
                f"row={best.get('source_row_number')} at {best['latitude']},{best['longitude']} "
                f"distance={dist_km:.3f}km from incident. Simulation/demo grid; not live station measurement."
            )
            if target_dt is not None and best.get("timestamp_utc"):
                note += f" Requested timestamp={timestamp_utc}; selected grid timestamp={best.get('timestamp_utc')}."
            if status != WindCoverageStatus.OK:
                note += " Nearest organizer cell is far; treat as out-of-coverage."
            return WindSample(
                wind_speed_kmh=best["wind_speed_kmh"],
                wind_bearing_deg=best["wind_bearing_deg"],
                timestamp_utc=best.get("timestamp_utc"),
                source=str(self.wind_grid_path),
                coverage_status=status,
                note=note,
                source_file=best.get("source_file") or Path(str(self.wind_grid_path)).name,
                source_row_number=best.get("source_row_number"),
                grid_id=best.get("grid_id"),
                grid_latitude=best["latitude"],
                grid_longitude=best["longitude"],
                distance_km=round(dist_km, 3),
                original_units={"wind_speed": "km/h", "wind_bearing": "degrees", "terrain_slope": "degrees", "fuel_dryness_index": "index 0-1"},
                is_primary_source=True,
                source_kind="organizer_provided_simulation_demo_grid",
            )

        # No organizer grid available at all -> cannot use NASA POWER silently.
        return WindSample(
            coverage_status=WindCoverageStatus.MISSING,
            source=str(self.wind_grid_path),
            note="Organizer wind grid not available. No wind substituted.",
            is_primary_source=True,
            source_kind="organizer_grid_missing",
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
