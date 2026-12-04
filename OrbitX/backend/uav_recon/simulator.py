"""Deterministic simulated UAV telemetry for P05."""

from __future__ import annotations

from .schemas import CoveragePlan, SimulationResult, TelemetryFrame
from .wind_model import haversine_km


def _interp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def simulate_flight(
    plan: CoveragePlan,
    cruise_speed_kmh: float = 65.0,
    tick_s: float = 1.0,
    max_battery_min: float = 55.0,
    start_battery_pct: float = 100.0,
) -> SimulationResult:
    if tick_s <= 0:
        raise ValueError("tick_s must be > 0")
    if cruise_speed_kmh <= 0:
        raise ValueError("cruise_speed_kmh must be > 0")

    pts = [(wp.latitude, wp.longitude, wp.kind) for wp in plan.route]
    if len(pts) < 2:
        frame = TelemetryFrame(
            seq=0, timestamp_sim_s=0.0, latitude=pts[0][0] if pts else 0.0, longitude=pts[0][1] if pts else 0.0,
            speed_kmh=0.0, battery_pct=start_battery_pct, progress_pct=100.0, coverage_pct=plan.coverage_pct, phase="complete"
        )
        return SimulationResult(frames=[frame], total_duration_s=0.0, final_battery_pct=start_battery_pct, final_coverage_pct=plan.coverage_pct)

    # Build segments
    segments = []
    total_km = 0.0
    for i in range(len(pts) - 1):
        a = pts[i]
        b = pts[i + 1]
        d = haversine_km(a[0], a[1], b[0], b[1])
        segments.append((a, b, d))
        total_km += d
    if total_km <= 0:
        total_km = 1e-9

    speed_km_s = cruise_speed_kmh / 3600.0
    total_duration_s = (total_km / cruise_speed_kmh) * 3600.0
    frames: list[TelemetryFrame] = []
    t = 0.0
    seq = 0
    seg_idx = 0
    seg_offset_km = 0.0

    def state_at(distance_km: float):
        remaining = distance_km
        for a, b, d in segments:
            if remaining <= d or d == 0:
                tt = 0.0 if d == 0 else max(0.0, min(1.0, remaining / d))
                lat = _interp(a[0], b[0], tt)
                lon = _interp(a[1], b[1], tt)
                phase = "scanning" if b[2] == "scan" else ("turn" if b[2] == "turn" else "transit")
                return lat, lon, phase
            remaining -= d
        a, b, _ = segments[-1]
        return b[0], b[1], "complete"

    while t < total_duration_s - 1e-9:
        dist = min(total_km, speed_km_s * t)
        lat, lon, phase = state_at(dist)
        progress = min(100.0, dist / total_km * 100.0)
        battery = max(0.0, start_battery_pct - (t / 60.0) / max_battery_min * 100.0)
        coverage = min(plan.coverage_pct, plan.coverage_pct * progress / 100.0)
        frames.append(TelemetryFrame(
            seq=seq, timestamp_sim_s=round(t, 3), latitude=round(lat, 7), longitude=round(lon, 7),
            speed_kmh=round(cruise_speed_kmh, 3), battery_pct=round(battery, 3),
            progress_pct=round(progress, 3), coverage_pct=round(coverage, 3), phase=phase,  # type: ignore[arg-type]
        ))
        seq += 1
        t += tick_s

    # final frame
    lat, lon, _ = state_at(total_km)
    battery = max(0.0, start_battery_pct - (total_duration_s / 60.0) / max_battery_min * 100.0)
    frames.append(TelemetryFrame(
        seq=seq, timestamp_sim_s=round(total_duration_s, 3), latitude=round(lat, 7), longitude=round(lon, 7),
        speed_kmh=0.0, battery_pct=round(battery, 3), progress_pct=100.0, coverage_pct=round(plan.coverage_pct, 3), phase="complete"
    ))
    return SimulationResult(
        frames=frames,
        total_duration_s=round(total_duration_s, 3),
        final_battery_pct=round(battery, 3),
        final_coverage_pct=round(plan.coverage_pct, 3),
    )
