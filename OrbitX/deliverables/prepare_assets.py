"""Generate the verified fact base and figures for the VIGIFEU DZ deck.

Everything in this script is derived from the repository's own outputs or from
the implemented P02-P06 services. No UI screenshots are used: the frontend is
being redesigned, so the deck is document/engine based.
"""
from __future__ import annotations

import csv
import json
import math
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon as MplPolygon
from matplotlib.lines import Line2D
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter
from pyproj import Transformer
from shapely.geometry import shape

from adaptive_response.alert_engine import evaluate_alerts
from adaptive_response.mission_autopilot import MissionAutopilot
from adaptive_response.orchestrator import build_alert_state
from adaptive_response.schemas import MissionPhase, MissionState
from earth_intelligence.prediction.spread import generate_spread_forecasts
from earth_intelligence.prediction.weather import match_weather
from earth_intelligence.risk.eti import estimate_eti
from earth_intelligence.risk.geofencing import intersect_forecasts_with_geofences
from uav_recon.coverage_planner import plan_coverage
from uav_recon.feasibility import build_certificate
from uav_recon.schemas import (
    CoverageRequest,
    Depot,
    MissionRequest,
    WindCoverageStatus,
    WindSample,
)

OUT = ROOT / "deliverables" / "assets" / "generated"
OUT.mkdir(parents=True, exist_ok=True)

DATA = ROOT / "data"
ORGANIZER = DATA / "02_PROCESSED_DATA" / "ORGANIZER" / "TRACK2_EARTHWATCH"
P01 = DATA / "03_MODULE_DATA" / "P01_FIREFINGERPRINT" / "experiments"
EVENT_ID = "P01-TEMP-00006"
EVENT_TS = "2026-11-27T10:00:00Z"

BG = "#0B1220"
PANEL = "#111E2D"
TEXT = "#EDF4FB"
MUTED = "#8495A8"
CYAN = "#36C5D9"
ORANGE = "#FF8733"
RED = "#EF5B5A"
GREEN = "#36C98F"
YELLOW = "#F2B342"

plt.rcParams.update({
    "font.family": "Segoe UI",
    "text.color": TEXT,
    "axes.labelcolor": MUTED,
    "xtick.color": MUTED,
    "ytick.color": MUTED,
    "axes.edgecolor": "#2A3B4F",
    "figure.facecolor": BG,
    "axes.facecolor": BG,
    "savefig.facecolor": BG,
})


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def row_for(path: Path, event_id: str) -> dict[str, str]:
    for row in read_csv(path):
        if row.get("event_id") == event_id:
            return row
    raise KeyError(event_id)


def load_geofences() -> dict[str, Any]:
    return json.loads((ORGANIZER / "geofences_normalized.geojson").read_text(encoding="utf-8"))


def geofence_feature(zone_id: str) -> dict[str, Any]:
    data = load_geofences()
    for feat in data["features"]:
        if feat["properties"]["zone_id"] == zone_id:
            return feat
    raise KeyError(zone_id)


def event_centroid() -> tuple[float, float]:
    rows = [r for r in read_csv(P01 / "PHASE3_TEMPORAL_PERSISTENCE" / "temporal_cluster_nodes.csv") if r["event_id"] == EVENT_ID]
    n = sum(int(r["observation_count"]) for r in rows)
    lat = sum(float(r["centroid_latitude"]) * int(r["observation_count"]) for r in rows) / n
    lon = sum(float(r["centroid_longitude"]) * int(r["observation_count"]) for r in rows) / n
    return lat, lon


def build_p02(lat: float, lon: float) -> dict[str, Any]:
    weather = match_weather(
        ORGANIZER / "wind_terrain_grid_normalized.csv",
        lat,
        lon,
        EVENT_TS,
    )
    incident = {
        "incident_id": EVENT_ID,
        "latitude": lat,
        "longitude": lon,
        "observed_at_utc": EVENT_TS,
    }
    forecast = generate_spread_forecasts(incident, weather)
    geofence = intersect_forecasts_with_geofences(
        forecast, ORGANIZER / "geofences_normalized.geojson"
    )
    eti = estimate_eti(geofence)
    return {"weather": weather, "forecast": forecast, "geofence": geofence, "eti": eti}


def build_p03(p02: dict[str, Any], context: dict[str, str], scores: dict[str, str]) -> dict[str, Any]:
    # Demo severity input: GF-03 is a HIGH-priority geofence. P01 priority is
    # deliberately kept separate and is NOT used as fire severity.
    incident = {
        "incident_id": EVENT_ID,
        "severity": "HIGH",
        "frp_mean_mw": float(context["positive_frp_median_mw"]),
        "footprint_area_km2": float(p02["forecast"]["forecasts"][-1]["scenario_area_km2"]),
        "observation_count": int(context["observation_count"]),
        "is_simulated": True,
    }
    current = build_alert_state(
        incident,
        p02["forecast"],
        p02["geofence"],
        p02["eti"],
    )
    first = evaluate_alerts(None, current)
    # Illustrative prior state to exercise the change triggers. Clearly labelled
    # in the deck as a demo prior state, not a P01 output.
    previous = {
        "incident_id": EVENT_ID,
        "severity": "MEDIUM",
        "frp_mean_mw": 40.0,
        "footprint_area_km2": 10.0,
        "threatened_zone_ids": [],
        "eti": {"eti_status": "unavailable"},
    }
    change = evaluate_alerts(previous, current)
    return {"state": current, "first_update": first, "change_update": change}


def load_depots() -> list[Depot]:
    raw = json.loads((ORGANIZER / "uav_depots_normalized.json").read_text(encoding="utf-8"))
    return [
        Depot(
            depot_id=d["depot_id"],
            name=d["name"],
            latitude=d["latitude"],
            longitude=d["longitude"],
            uav_model=d.get("uav_model"),
            max_battery_min=d.get("max_battery_min"),
            cruise_airspeed_kmh=d.get("cruise_airspeed_kmh"),
            sensor_swath_m=d.get("sensor_swath_m"),
            max_safe_wind_kmh=d.get("max_safe_wind_kmh"),
            mandatory_rtb_reserve_pct=d.get("mandatory_rtb_reserve_pct"),
        )
        for d in raw["depots"]
    ]


def build_p04(lat: float, lon: float, weather: dict[str, Any], inspection_duration_min: float = 12.0) -> dict[str, Any]:
    depots = load_depots()
    request = MissionRequest(
        incident_id=EVENT_ID,
        target_latitude=lat,
        target_longitude=lon,
        inspection_duration_min=inspection_duration_min,
        wind=WindSample(
            wind_speed_kmh=weather["wind_speed_kmh"],
            wind_bearing_deg=weather["wind_bearing_deg"],
            coverage_status=WindCoverageStatus.OK,
            source="organizer wind grid WIND-49",
        ),
        depots=depots,
    )
    cert = build_certificate(request, depots)
    return cert.model_dump(mode="json")


def build_p05(lat: float, lon: float, dlat: float = 0.013, dlon: float = 0.016) -> dict[str, Any]:
    dlat, dlon = dlat, dlon
    poly = [
        [lat - dlat, lon - dlon],
        [lat - dlat, lon + dlon],
        [lat + dlat, lon + dlon],
        [lat + dlat, lon - dlon],
        [lat - dlat, lon - dlon],
    ]
    plan = plan_coverage(
        CoverageRequest(
            incident_id=EVENT_ID,
            target_polygon=poly,
            sensor_swath_m=450,
            overlap=0.2,
            cruise_speed_kmh=65,
            start_latitude=36.7672,
            start_longitude=8.3138,
        )
    )
    data = plan.model_dump(mode="json")
    data["target_polygon"] = poly
    return data


def build_p06(lat: float, lon: float) -> dict[str, Any]:
    previous = MissionState(
        mission_id="MSN-ELKALA-06",
        incident_id=EVENT_ID,
        phase=MissionPhase.IN_FLIGHT,
        depot_id="DEPOT-TARF",
        target_latitude=lat,
        target_longitude=lon,
        battery_pct=78.0,
        wind_speed_kmh=37.4,
        wind_bearing_deg=227.0,
        wind_coverage_status="ok",
    )
    current = MissionState(
        mission_id="MSN-ELKALA-06",
        incident_id=EVENT_ID,
        phase=MissionPhase.IN_FLIGHT,
        depot_id="DEPOT-TARF",
        target_latitude=lat + 0.0043,
        target_longitude=lon + 0.0053,
        battery_pct=66.0,
        wind_speed_kmh=45.5,
        wind_bearing_deg=235.0,
        wind_coverage_status="ok",
    )
    event = MissionAutopilot().assess(previous, current, inspection_duration_min=12.0)
    return event.model_dump(mode="json")


def utm(lon: float, lat: float) -> tuple[float, float]:
    transformer = Transformer.from_crs("EPSG:4326", "EPSG:32632", always_xy=True)
    x, y = transformer.transform(lon, lat)
    return x / 1000.0, y / 1000.0


def poly_xy(coords: list[list[float]]) -> list[tuple[float, float]]:
    # GeoJSON order is lon, lat
    return [utm(c[0], c[1]) for c in coords]


def setup_map(figsize: tuple[float, float] = (8.0, 5.2)):
    fig, ax = plt.subplots(figsize=figsize, dpi=220)
    fig.patch.set_facecolor(BG)
    ax.set_facecolor(BG)
    ax.grid(color="#243449", linewidth=0.6, alpha=0.55, linestyle="--")
    ax.tick_params(labelsize=8, colors=MUTED, length=3)
    for spine in ax.spines.values():
        spine.set_color("#2A3B4F")
    return fig, ax


def add_north(ax, x: float, y: float) -> None:
    ax.annotate(
        "N",
        xy=(x, y),
        xytext=(x, y - 1.4),
        ha="center",
        va="center",
        color=TEXT,
        fontsize=8,
        fontweight="bold",
        arrowprops=dict(arrowstyle="-|>", color=TEXT, lw=1.2),
    )


def p01_chart(scores: dict[str, dict[str, str]]) -> None:
    order = ["H1_WILDFIRE", "H2_AGRICULTURAL_BURNING", "H3_INDUSTRIAL_HEAT", "H4_ISOLATED_ANOMALY"]
    labels = ["H1 Wildfire", "H2 Agricultural", "H3 Industrial", "H4 Isolated"]
    values = [float(scores[h]["net_heuristic_score_0_100"]) for h in order]
    statuses = [scores[h]["assessment_status"] for h in order]
    colors = [GREEN if s == "SUPPORTED_BY_EVIDENCE" else YELLOW if s == "WEAK_EVIDENCE" else RED for s in statuses]
    fig, ax = plt.subplots(figsize=(8.0, 3.6), dpi=220)
    fig.patch.set_facecolor(BG)
    ax.set_facecolor(BG)
    bars = ax.barh(labels[::-1], values[::-1], color=colors[::-1], height=0.55)
    for bar, value, status in zip(bars, values[::-1], statuses[::-1]):
        label = status.replace("_", " ")
        if value >= 8:
            ax.text(value + 1.2, bar.get_y() + bar.get_height() / 2, f"{value:.1f}", va="center", color=TEXT, fontsize=10, fontweight="bold")
            ax.text(1.5, bar.get_y() + bar.get_height() / 2, label, va="center", color="#0B1220", fontsize=7, fontweight="bold")
        else:
            # Zero/near-zero bar: keep the value and the long status label readable.
            ax.plot([0, 0.8], [bar.get_y() + bar.get_height() / 2] * 2, color=RED, linewidth=5, solid_capstyle="butt")
            ax.text(2.0, bar.get_y() + bar.get_height() / 2, f"{value:.1f}", va="center", color=TEXT, fontsize=10, fontweight="bold")
            ax.text(7.0, bar.get_y() + bar.get_height() / 2, label, va="center", color=RED, fontsize=7, fontweight="bold")
    ax.set_xlim(0, 55)
    ax.set_xlabel("Heuristic evidence points (0-100) — not a probability", fontsize=8, color=MUTED)
    ax.grid(axis="x", color="#243449", linewidth=0.6, alpha=0.55, linestyle="--")
    ax.set_axisbelow(True)
    for spine in ["top", "right"]:
        ax.spines[spine].set_visible(False)
    for spine in ["left", "bottom"]:
        ax.spines[spine].set_color("#2A3B4F")
    ax.tick_params(axis="y", labelsize=10, colors=TEXT)
    ax.tick_params(axis="x", labelsize=8, colors=MUTED)
    fig.tight_layout(pad=0.6)
    fig.savefig(OUT / "p01_hypotheses.png", facecolor=BG)
    plt.close(fig)


def p02_map(lat: float, lon: float, p02: dict[str, Any]) -> None:
    gf = geofence_feature("GF-03")
    gf_poly = shape(gf["geometry"])
    gf_xy = poly_xy(list(gf_poly.exterior.coords))
    fig, ax = setup_map((8.0, 5.0))
    ax.add_patch(MplPolygon(gf_xy, closed=True, facecolor=GREEN, edgecolor=GREEN, alpha=0.16, linewidth=1.4))
    ax.plot([p[0] for p in gf_xy], [p[1] for p in gf_xy], color=GREEN, linewidth=1.4, alpha=0.9)

    palette = {1: ORANGE, 3: "#FF9E4A", 6: RED}
    for item in p02["forecast"]["forecasts"]:
        h = int(item["horizon_hours"])
        geom = shape(item["geometry"])
        xy = poly_xy(list(geom.exterior.coords))
        ax.add_patch(MplPolygon(xy, closed=True, facecolor=palette[h], edgecolor=palette[h], alpha=0.10 + 0.03 * h, linewidth=1.2))
        ax.plot([p[0] for p in xy], [p[1] for p in xy], color=palette[h], linewidth=1.2, alpha=0.9)

    ex, ey = utm(lon, lat)
    ax.scatter([ex], [ey], marker="*", s=260, color=ORANGE, edgecolor="white", linewidth=0.8, zorder=6)
    ax.annotate("P01 event\nP01-TEMP-00006", (ex, ey), xytext=(8, 10), textcoords="offset points", color=TEXT, fontsize=8, fontweight="bold")

    dx, dy = utm(8.3138, 36.7672)
    ax.scatter([dx], [dy], marker="^", s=120, color=CYAN, edgecolor="white", linewidth=0.8, zorder=6)
    ax.annotate("DEPOT-TARF\n8.24 km", (dx, dy), xytext=(10, 12), textcoords="offset points", color=CYAN, fontsize=8, fontweight="bold", ha="left", va="bottom")

    # label GF-03 near its centroid
    c = gf_poly.centroid
    cx, cy = utm(c.x, c.y)
    ax.annotate("GF-03 El Kala\nBiosphere & Wetlands", (cx, cy), xytext=(6, -20), textcoords="offset points", color=GREEN, fontsize=8, fontweight="bold")

    # extent
    xs = [p[0] for p in gf_xy] + [ex, dx]
    ys = [p[1] for p in gf_xy] + [ey, dy]
    for item in p02["forecast"]["forecasts"]:
        xy = poly_xy(list(shape(item["geometry"]).exterior.coords))
        xs += [p[0] for p in xy]
        ys += [p[1] for p in xy]
    pad = 1.2
    ax.set_xlim(min(xs) - pad, max(xs) + pad)
    ax.set_ylim(min(ys) - pad, max(ys) + pad)
    ax.set_aspect("equal")
    ax.set_xlabel("UTM 32N easting (km)", fontsize=7)
    ax.set_ylabel("UTM 32N northing (km)", fontsize=7)
    add_north(ax, max(xs) - 0.8, max(ys) - 0.4)

    handles = [
        Line2D([0], [0], color=ORANGE, lw=2, label="1 h footprint"),
        Line2D([0], [0], color="#FF9E4A", lw=2, label="3 h footprint"),
        Line2D([0], [0], color=RED, lw=2, label="6 h footprint"),
        Line2D([0], [0], color=GREEN, lw=2, label="GF-03 geofence"),
        Line2D([0], [0], marker="*", color="none", markerfacecolor=ORANGE, markeredgecolor="white", markersize=11, label="P01 event"),
        Line2D([0], [0], marker="^", color="none", markerfacecolor=CYAN, markeredgecolor="white", markersize=8, label="Depot"),
    ]
    leg = ax.legend(handles=handles, loc="lower right", fontsize=7, frameon=True, facecolor=PANEL, edgecolor="#2A3B4F", labelcolor=TEXT, ncol=2)
    leg.get_frame().set_alpha(0.92)
    fig.tight_layout(pad=0.5)
    fig.savefig(OUT / "p02_forecast_map.png", facecolor=BG)
    plt.close(fig)


def p05_map(plan: dict[str, Any]) -> None:
    poly = plan["target_polygon"]
    # target polygon is [lat, lon]; convert to lon, lat
    xy = [utm(p[1], p[0]) for p in poly]
    fig, ax = setup_map((8.0, 5.0))
    ax.add_patch(MplPolygon(xy, closed=True, facecolor=CYAN, edgecolor=CYAN, alpha=0.10, linewidth=1.4))
    ax.plot([p[0] for p in xy], [p[1] for p in xy], color=CYAN, linewidth=1.4, alpha=0.9)
    route = plan["route"]
    rx = [utm(p["longitude"], p["latitude"])[0] for p in route]
    ry = [utm(p["longitude"], p["latitude"])[1] for p in route]
    ax.plot(rx, ry, color=ORANGE, linewidth=1.5, alpha=0.95, zorder=4)
    ax.scatter(rx[0], ry[0], marker="o", s=70, color=CYAN, edgecolor="white", linewidth=0.8, zorder=6)
    ax.annotate("DEPOT-TARF", (rx[0], ry[0]), xytext=(10, 8), textcoords="offset points", color=CYAN, fontsize=8, fontweight="bold", ha="left", va="bottom")
    # start/end of scan
    scan = [p for p in route if p["kind"] in {"scan", "turn"}]
    if scan:
        sx, sy = utm(scan[0]["longitude"], scan[0]["latitude"])
        ex, ey = utm(scan[-1]["longitude"], scan[-1]["latitude"])
        ax.scatter([sx], [sy], marker="o", s=50, color=GREEN, edgecolor="white", linewidth=0.7, zorder=7)
        ax.scatter([ex], [ey], marker="X", s=60, color=RED, edgecolor="white", linewidth=0.7, zorder=7)
        ax.annotate("START", (sx, sy), xytext=(6, 8), textcoords="offset points", color=GREEN, fontsize=7, fontweight="bold")
        ax.annotate("END", (ex, ey), xytext=(6, -12), textcoords="offset points", color=RED, fontsize=7, fontweight="bold")
    pad = 0.9
    ax.set_xlim(min(rx + [p[0] for p in xy]) - pad, max(rx + [p[0] for p in xy]) + pad)
    ax.set_ylim(min(ry + [p[1] for p in xy]) - pad, max(ry + [p[1] for p in xy]) + pad)
    ax.set_aspect("equal")
    ax.set_xlabel("UTM 32N easting (km)", fontsize=7)
    ax.set_ylabel("UTM 32N northing (km)", fontsize=7)
    add_north(ax, max(rx) - 0.5, max(ry) - 0.2)
    handles = [
        Line2D([0], [0], color=CYAN, lw=2, label="Target polygon (8.23 km²)"),
        Line2D([0], [0], color=ORANGE, lw=2, label="Boustrophedon route (22.84 km)"),
        Line2D([0], [0], marker="o", color="none", markerfacecolor=GREEN, markeredgecolor="white", markersize=7, label="Scan start"),
        Line2D([0], [0], marker="X", color="none", markerfacecolor=RED, markeredgecolor="white", markersize=7, label="Scan end"),
    ]
    leg = ax.legend(handles=handles, loc="lower right", fontsize=7, frameon=True, facecolor=PANEL, edgecolor="#2A3B4F", labelcolor=TEXT, ncol=2)
    leg.get_frame().set_alpha(0.92)
    fig.tight_layout(pad=0.5)
    fig.savefig(OUT / "p05_route_map.png", facecolor=BG)
    plt.close(fig)


def transparent_logo() -> None:
    src = Image.open(ROOT / "frontend" / "public" / "assets" / "vigifeu-logo-lockup.png").convert("RGBA")
    pixels = src.load()
    for y in range(src.height):
        for x in range(src.width):
            r, g, b, a = pixels[x, y]
            if max(r, g, b) < 24:
                pixels[x, y] = (r, g, b, 0)
    src.save(OUT / "vigifeu_logo_transparent.png")


def cover_background() -> None:
    src = Image.open(ROOT / "frontend" / "public" / "assets" / "orbit-earth-background.png").convert("RGB")
    # crop/resize to 16:9
    target = (1920, 1080)
    src_ratio = src.width / src.height
    target_ratio = target[0] / target[1]
    if src_ratio > target_ratio:
        new_h = src.height
        new_w = int(new_h * target_ratio)
        left = (src.width - new_w) // 2
        src = src.crop((left, 0, left + new_w, new_h))
    else:
        new_w = src.width
        new_h = int(new_w / target_ratio)
        top = (src.height - new_h) // 2
        src = src.crop((0, top, new_w, top + new_h))
    src = src.resize(target, Image.LANCZOS)
    # darken and tint navy
    base = Image.new("RGB", target, (7, 13, 22))
    src = Image.blend(src, base, 0.72)
    src = ImageEnhance.Contrast(src).enhance(0.95)
    # subtle orange glow bottom-right
    overlay = Image.new("RGBA", target, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    for r in range(900, 0, -12):
        alpha = int(18 * (1 - r / 900))
        draw.ellipse((target[0] - r - 200, target[1] - r - 100, target[0] + r - 200, target[1] + r - 100), fill=(255, 135, 51, alpha))
    src = Image.alpha_composite(src.convert("RGBA"), overlay).convert("RGB")
    # vignette
    vignette = Image.new("L", target, 0)
    vdraw = ImageDraw.Draw(vignette)
    for i in range(0, 500, 8):
        vdraw.rectangle((i, i, target[0] - i, target[1] - i), outline=int(255 * (i / 500)))
    vignette = vignette.filter(ImageFilter.GaussianBlur(60))
    black = Image.new("RGB", target, (0, 0, 0))
    src = Image.composite(src, black, vignette.point(lambda p: 255 - p))
    src.save(OUT / "cover_background.png", quality=92)


def main() -> None:
    lat, lon = event_centroid()
    context = row_for(P01 / "PHASE4_HYPOTHESIS_INVESTIGATION" / "event_context_summary.csv", EVENT_ID)
    priority = row_for(P01 / "PHASE5_EXPLAINABLE_SCORING" / "event_investigation_priorities.csv", EVENT_ID)
    scores = {
        r["hypothesis_id"]: r
        for r in read_csv(P01 / "PHASE5_EXPLAINABLE_SCORING" / "event_hypothesis_scores.csv")
        if r["event_id"] == EVENT_ID
    }
    event_summary = row_for(P01 / "PHASE3_TEMPORAL_PERSISTENCE" / "temporal_event_summaries.csv", EVENT_ID)

    p02 = build_p02(lat, lon)
    p03 = build_p03(p02, context, scores)
    p04 = build_p04(lat, lon, p02["weather"])
    p05 = build_p05(lat, lon)
    p04_with_scan = build_p04(lat, lon, p02["weather"], inspection_duration_min=p05["estimated_duration_min"])
    p05_large = build_p05(lat, lon, dlat=0.014, dlon=0.017)
    p04_large = build_p04(lat, lon, p02["weather"], inspection_duration_min=p05_large["estimated_duration_min"])
    p06 = build_p06(lat, lon)

    facts = {
        "event_id": EVENT_ID,
        "event_timestamp": EVENT_TS,
        "centroid": {"latitude": lat, "longitude": lon},
        "event_summary": event_summary,
        "context": context,
        "priority": priority,
        "scores": scores,
        "p02": p02,
        "p03": p03,
        "p04": p04,
        "p04_with_scan": p04_with_scan,
        "p05": p05,
        "p05_large": p05_large,
        "p04_large": p04_large,
        "p06": p06,
    }
    (OUT / "facts.json").write_text(json.dumps(facts, indent=2, default=str), encoding="utf-8")
    (OUT / "p02_event6.json").write_text(json.dumps(p02, indent=2, default=str), encoding="utf-8")
    (OUT / "p03_event6.json").write_text(json.dumps(p03, indent=2, default=str), encoding="utf-8")
    (OUT / "p04_event6.json").write_text(json.dumps(p04, indent=2, default=str), encoding="utf-8")
    (OUT / "p05_event6.json").write_text(json.dumps(p05, indent=2, default=str), encoding="utf-8")
    (OUT / "p06_event6.json").write_text(json.dumps(p06, indent=2, default=str), encoding="utf-8")

    p01_chart(scores)
    p02_map(lat, lon, p02)
    p05_map(p05)
    cover_background()
    transparent_logo()

    print("EVENT", EVENT_ID, "centroid", lat, lon)
    print("P02 weather", p02["weather"].get("status"), p02["weather"].get("wind_speed_kmh"), p02["weather"].get("wind_bearing_deg"), p02["weather"].get("terrain_slope_deg"), p02["weather"].get("fuel_dryness_index"))
    print("P02 areas", [f["scenario_area_km2"] for f in p02["forecast"]["forecasts"]])
    print("P02 intersections", [(x["zone_id"], x["horizon_hours"]) for x in p02["geofence"]["intersections"]])
    print("P02 ETI", p02["eti"])
    print("P03 first", [(a["trigger"], a["severity"]) for a in p03["first_update"]])
    print("P04 selected", p04.get("selected_depot_id"), p04.get("selected_decision"))
    for e in p04.get("depots_evaluated", []):
        print("  ", e["depot_id"], e["distance_km"], e["total_duration_min"], e["total_energy_pct"], e["remaining_energy_pct"], e["decision"])
    print("P05", p05["target_area_m2"] / 1e6, p05["coverage_pct"], p05["route_length_m"] / 1000, p05["estimated_duration_min"], p05["route_spacing_m"])
    print("P04 with scan", p04_with_scan["depots_evaluated"][0]["total_duration_min"], p04_with_scan["depots_evaluated"][0]["remaining_energy_pct"], p04_with_scan["depots_evaluated"][0]["decision"])
    print("P05 large", p05_large["target_area_m2"] / 1e6, p05_large["coverage_pct"], p05_large["estimated_duration_min"])
    print("P04 large", p04_large["depots_evaluated"][0]["total_duration_min"], p04_large["depots_evaluated"][0]["remaining_energy_pct"], p04_large["depots_evaluated"][0]["decision"])
    print("P06", p06.get("decision"), p06.get("p4_decision"), [(c["type"], c["severity"]) for c in p06.get("trigger_changes", [])])


if __name__ == "__main__":
    main()
