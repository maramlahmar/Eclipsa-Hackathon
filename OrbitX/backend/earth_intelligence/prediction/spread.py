"""Configurable, illustrative wind-driven wildfire scenarios.

This is a simplified rule-based scenario generator.
Coefficients are provisional and are not calibrated against
observed wildfire propagation.
"""

from __future__ import annotations

from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from math import hypot, isfinite
from typing import Any

from pyproj import CRS, Transformer
from shapely import affinity, transform as shapely_transform
from shapely.geometry import Point, mapping, shape



@dataclass(frozen=True)
class SpreadConfig:
    initial_radius_m: float = 250.0

    base_rate_kmh: float = 0.10
    wind_factor: float = 0.015
    slope_factor: float = 0.005
    dryness_factor: float = 0.25

    crosswind_ratio: float = 0.35
    max_rate_kmh: float = 5.0

    wind_direction_convention: str = "from"


def _number(value: Any, name: str) -> float:
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{name} must be numeric.") from exc

    if not isfinite(result):
        raise ValueError(f"{name} must be finite.")

    return result


def _validate_config(config: SpreadConfig) -> None:
    fields = (
        "initial_radius_m",
        "base_rate_kmh",
        "wind_factor",
        "slope_factor",
        "dryness_factor",
        "crosswind_ratio",
        "max_rate_kmh",
    )

    values = {
        name: _number(getattr(config, name), name)
        for name in fields
    }

    if values["initial_radius_m"] <= 0:
        raise ValueError("initial_radius_m must be positive.")

    for name in (
        "base_rate_kmh",
        "wind_factor",
        "slope_factor",
        "dryness_factor",
    ):
        if values[name] < 0:
            raise ValueError(f"{name} cannot be negative.")

    if not 0 < values["crosswind_ratio"] <= 1:
        raise ValueError("crosswind_ratio must be in (0, 1].")

    if values["max_rate_kmh"] <= 0:
        raise ValueError("max_rate_kmh must be positive.")

    if config.wind_direction_convention not in {"from", "to"}:
        raise ValueError(
            "wind_direction_convention must be 'from' or 'to'."
        )


def _incident_location(
    incident: dict[str, Any],
) -> tuple[float, float]:

    location = incident.get("location") or {}

    if not isinstance(location, dict):
        raise ValueError("Incident location must be a dictionary.")

    lat = location.get("latitude", incident.get("latitude"))
    lon = location.get("longitude", incident.get("longitude"))

    if lat is None or lon is None:
        raise ValueError(
            "Incident must provide latitude and longitude."
        )

    lat = _number(lat, "latitude")
    lon = _number(lon, "longitude")

    if not -90 <= lat <= 90:
        raise ValueError("Latitude outside WGS84 range.")

    if not -180 <= lon <= 180:
        raise ValueError("Longitude outside WGS84 range.")

    return lat, lon


def _prepare_footprint(
    incident: dict[str, Any],
    forward: Any,
    config: SpreadConfig,
    lat: float,
    lon: float,
):
    footprint = incident.get("footprint")

    if not footprint:
        return Point(0.0, 0.0), None, config.initial_radius_m

    try:
        geographic = shape(footprint)
    except Exception as exc:
        raise ValueError("Invalid GeoJSON incident footprint.") from exc

    if (
        geographic.is_empty
        or not geographic.is_valid
        or geographic.geom_type not in {"Polygon", "MultiPolygon"}
    ):
        raise ValueError(
            "Incident footprint must be a valid Polygon or MultiPolygon."
        )

    minx, miny, maxx, maxy = geographic.bounds

    if (
        minx < -180 or maxx > 180
        or miny < -90 or maxy > 90
    ):
        raise ValueError("Footprint coordinates must use WGS84.")

    initial_geom = shapely_transform(geographic, forward, interleaved=False)

    if initial_geom.is_empty or not initial_geom.is_valid:
        raise ValueError("Projected initial footprint is invalid.")

    center = initial_geom.centroid

    minx, miny, maxx, maxy = initial_geom.bounds

    seed_radius = max(
        config.initial_radius_m,
        hypot(maxx - minx, maxy - miny) / 2.0,
    )

    return center, initial_geom, seed_radius


def _rate_components(
    weather: dict[str, Any],
    config: SpreadConfig,
) -> dict[str, float]:

    if weather.get("status") != "matched":
        raise ValueError("A matched weather record is required.")

    wind = _number(
        weather.get("wind_speed_kmh"),
        "wind_speed_kmh",
    )

    bearing = _number(
        weather.get("wind_bearing_deg"),
        "wind_bearing_deg",
    )

    slope = _number(
        weather.get("terrain_slope_deg"),
        "terrain_slope_deg",
    )

    dryness = _number(
        weather.get("fuel_dryness_index"),
        "fuel_dryness_index",
    )

    if wind < 0:
        raise ValueError("Wind speed cannot be negative.")

    if not 0 <= bearing < 360:
        raise ValueError("Wind bearing must be in [0, 360).")

    if not 0 <= slope <= 90:
        raise ValueError("Terrain slope must be in [0, 90].")

    if not 0 <= dryness <= 1:
        raise ValueError("Fuel dryness must be in [0, 1].")

    components = {
        "base": config.base_rate_kmh,
        "wind": config.wind_factor * wind,
        "slope": config.slope_factor * slope,
        "dryness": config.dryness_factor * dryness,
    }

    raw_rate = sum(components.values())

    components["uncapped_total"] = raw_rate
    components["effective_rate"] = min(
        raw_rate,
        config.max_rate_kmh,
    )

    return components


def generate_spread_forecasts(
    incident: dict[str, Any],
    weather: dict[str, Any],
    config: SpreadConfig | None = None,
) -> dict[str, Any]:
    """Generate 1h, 3h and 6h illustrative spread geometries."""

    config = config or SpreadConfig()

    _validate_config(config)

    if weather.get("status") != "matched":
        return {
            "status": "unavailable",
            "incident_id": incident.get("incident_id"),
            "reason": "No matched environmental record is available.",
            "forecasts": [],
        }

    lat, lon = _incident_location(incident)

    components = _rate_components(weather, config)
    rate = components["effective_rate"]

    raw_bearing = float(weather["wind_bearing_deg"])

    if config.wind_direction_convention == "from":
        bearing_to = (raw_bearing + 180.0) % 360.0
    else:
        bearing_to = raw_bearing

    local_crs = CRS.from_proj4(
        f"+proj=aeqd +lat_0={lat} +lon_0={lon} "
        "+datum=WGS84 +units=m +no_defs"
    )

    forward = Transformer.from_crs(
        "EPSG:4326",
        local_crs,
        always_xy=True,
    ).transform

    inverse = Transformer.from_crs(
        local_crs,
        "EPSG:4326",
        always_xy=True,
    ).transform

    center, initial_geom, seed_radius = _prepare_footprint(
        incident,
        forward,
        config,
        lat,
        lon,
    )

    forecasts = []

    rotation_deg = 90.0 - bearing_to

    for horizon in (1, 3, 6):

        downwind_extension_m = rate * horizon * 1000.0

        major_radius = seed_radius + downwind_extension_m

        minor_radius = (
            seed_radius
            + downwind_extension_m * config.crosswind_ratio
        )

        unit_circle = Point(
            center.x,
            center.y,
        ).buffer(1.0, quad_segs=48)

        ellipse = affinity.scale(
            unit_circle,
            xfact=major_radius,
            yfact=minor_radius,
        )

        ellipse = affinity.rotate(
            ellipse,
            rotation_deg,
            origin=(center.x, center.y),
        )

        # Preserve the original P01 geometry.
        if initial_geom is not None:
            scenario = ellipse.union(initial_geom)
        else:
            scenario = ellipse

        if scenario.is_empty or not scenario.is_valid:
            raise ValueError(
                f"Invalid forecast geometry at {horizon}h."
            )

        geographic = shapely_transform(scenario, inverse, interleaved=False)

        if geographic.is_empty or not geographic.is_valid:
            raise ValueError(
                f"Invalid geographic geometry at {horizon}h."
            )

        forecasts.append({
            "horizon_hours": horizon,
            "geometry": mapping(geographic),
            "estimated_scenario_rate_kmh": round(rate, 4),
            "rate_components_kmh": {
                key: round(value, 4)
                for key, value in components.items()
            },
            "scenario_area_km2": round(
                scenario.area / 1_000_000.0,
                4,
            ),
            "wind_direction_to_deg": round(bearing_to, 2),
            "initial_footprint_preserved": True,
            "status": "illustrative_scenario_not_validated",
        })

    return {
        "status": "generated",
        "incident_id": incident.get("incident_id"),

        "generated_at_utc": (
            datetime.now(timezone.utc)
            .isoformat()
            .replace("+00:00", "Z")
        ),

        "geometry_crs": "EPSG:4326",

        "environment": {
            "source_type": weather.get("source_type"),
            "matched_at_utc": weather.get("matched_at_utc"),
            "distance_km": weather.get("distance_km"),
            "wind_speed_kmh": weather.get("wind_speed_kmh"),
            "wind_bearing_deg": weather.get("wind_bearing_deg"),
            "wind_direction_convention": (
                config.wind_direction_convention
            ),
            "terrain_slope_deg": weather.get("terrain_slope_deg"),
            "fuel_dryness_index": weather.get("fuel_dryness_index"),
        },

        "rate_components_kmh": {
            key: round(value, 4)
            for key, value in components.items()
        },

        "assumptions": {
            **asdict(config),

            "rate_formula": (
                "base_rate_kmh + wind_factor*wind_speed_kmh + "
                "slope_factor*terrain_slope_deg + "
                "dryness_factor*fuel_dryness_index"
            ),

            "wind_direction_convention_status": (
                "unverified_assumption_confirm_with_organizer"
            ),

            "slope_aspect_available": False,

            "initial_footprint_source": (
                "P01" if initial_geom is not None
                else "assumed_circle"
            ),

            "model_limitation": (
                "Simplified directional scenario only. "
                "Not a calibrated wildfire behaviour model "
                "or a verified burn perimeter."
            ),
        },

        "uncertainty": [
            "Organizer wind/terrain grid is simulation/demo data.",
            "Weather grid has coarse spatial resolution.",
            "Spread coefficients are uncalibrated.",
            "Wind direction convention is unverified.",
            "Terrain slope aspect is unavailable.",
            "Fuel dryness is represented by one matched value.",
            "No dynamic fuel, fire intensity or atmospheric feedback model.",
            (
                "When no P01 footprint is supplied, "
                "an assumed initial radius is used."
            ),
        ],

        "forecasts": forecasts,
    }
