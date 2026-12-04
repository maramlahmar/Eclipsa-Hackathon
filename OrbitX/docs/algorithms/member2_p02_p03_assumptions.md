# Member 2 implementation notes — P02 and P03

## Data sources

Use only the prepared/normalized files:

- `data/02_PROCESSED_DATA/ORGANIZER/TRACK2_EARTHWATCH/wind_terrain_grid_normalized.csv`
- `data/02_PROCESSED_DATA/ORGANIZER/TRACK2_EARTHWATCH/geofences_normalized.geojson`
- ERA5 may be used only as historical reanalysis context, never as a current forecast.

The organizer wind/terrain file contains 6,000 rows and 121 distinct timestamps in the inspected archive. The data readiness handoff states 473 timestamps; this discrepancy should be reconciled by the data-preparation owner. Code must inspect the actual file rather than hard-code a row or timestamp count.

The wind grid has 50 unique spatial nodes. Its latitude range is 31.0–36.6 and longitude range is -1.0–8.9. It is a coarse organizer simulation grid, not a live meteorological forecast. The default nearest-node match tolerance of 120 km and time tolerance of 1 hour are provisional, configurable assumptions. Every match reports its actual distance and time difference. No spatial extrapolation is performed.

The wind direction convention is not confirmed in the data contract. `SpreadConfig.wind_direction_convention` defaults to the conventional meteorological "from" interpretation, but this must be verified with the organizer. It is exposed in the output as an unverified assumption.

Only four organizer demonstration geofences are supplied. Their `verification_status` is retained. Results must not be described as complete national protected-area coverage.

## P02 spread scenario

The spread rate is an illustrative heuristic:

`rate_kmh = base_rate + wind_factor*wind_speed_kmh + slope_factor*slope_degrees + dryness_factor*fuel_dryness_index`

Defaults are configurable and uncalibrated. The generated ellipses are scenario geometries, not certified fire perimeters or validated physical fire behaviour predictions. Missing weather means no forecast is generated.

The 1h/3h/6h geometries are tested for validity. All geographical exchange geometries use GeoJSON WGS84 longitude/latitude order.

## ETI

ETI is emitted only as a discrete forecast-horizon interval when a supplied forecast first intersects a geofence. For example, first intersection at 3h means (1h, 3h]. This is not an exact arrival time. No intersection within supplied horizons means ETI unavailable, not proof of no future impact.

## P03 alert rules

Prototype defaults are configurable and uncalibrated:
- FRP mean increase ratio: 25%.
- Footprint area expansion ratio: 20%.
- URGENT ETI upper bound: 1 hour.

Triggers:
- NEW: first state for incident.
- ESCALATION: severity rank rises or mean FRP crosses the configured increase ratio.
- EXPANSION: footprint area crosses configured expansion ratio.
- THREAT: a newly intersected geofence appears.
- URGENT: a defensible bounded ETI upper limit crosses the configured warning threshold.

Missing ETI never creates URGENT. Repeated unchanged states do not create duplicate alerts. Alert history is stored in SQLite. Thresholds are demonstration settings and must be reviewed before any operational use.
