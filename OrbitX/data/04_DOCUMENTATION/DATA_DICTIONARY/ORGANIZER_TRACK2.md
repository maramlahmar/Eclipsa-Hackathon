# Data dictionary: Organizer track2_earthwatch (normalized)

Source raw files (immutable): `data/01_RAW_DATA/08_ORGANIZER_DATA/TRACK2_EARTHWATCH/`  
Normalized outputs: `data/02_PROCESSED_DATA/ORGANIZER/TRACK2_EARTHWATCH/`

## FIRMS thermal detections

Files:
- `firms_thermal_detections_normalized.csv` (clean rows)
- `firms_thermal_detections_rejected.csv` (invalid rows)
- `firms_thermal_detections_metadata.json`

| Field | Type | Description |
|---|---|---|
| detection_id | string | Organizer detection identifier. |
| acq_datetime_utc | ISO 8601 UTC / null | Normalized acquisition timestamp. |
| acq_time_raw | string | Original raw timestamp value. |
| latitude | float | WGS84 latitude. |
| longitude | float | WGS84 longitude. |
| frp_mw | float/null | Fire Radiative Power (MW), as provided. |
| confidence_raw | string/null | Original confidence value. |
| confidence_class | enum | `low`, `nominal`, `high`, `unknown`. |
| confidence_score | int/null | Ordinal mapping only; not calibrated probability. |
| satellite | string/null | Source satellite/sensor label. |
| daynight | string/null | `D` or `N`. |
| source_file | string | Raw source filename. |
| source_row_number | int | Row number in raw file. |
| is_valid | bool | Validity after normalization checks. |
| quality_flags | JSON array string | Validation/normalization flags. |

## EONET curated events

Files:
- `eonet_curated_events_normalized.json`
- `eonet_curated_events_metadata.json`

Event fields: `id`, `title`, `categories`, `category_ids`, `category_titles`, `geometry`, `source_file`, `is_simulated_or_curated`.

Geometry fields: `date_utc`, `date_raw`, `type`, `coordinates`.

## Geofences

File: `geofences_normalized.geojson` (FeatureCollection, EPSG:4326)

Properties: `zone_id`, `name`, `category`, `priority`, `source_file`, `source_format`, `verification_status`, `is_valid`.

## UAV depots

File: `uav_depots_normalized.json`

Depot fields: `depot_id`, `name`, `latitude`, `longitude`, `uav_model`, `max_battery_min`, `cruise_airspeed_kmh`, `sensor_swath_m`, `max_safe_wind_kmh`, `mandatory_rtb_reserve_pct`, `source_file`, `coordinate_confidence`, `availability_status`, `authorization_status`, `is_simulation_depot`.

## Wind/terrain grid

Files:
- `wind_terrain_grid_normalized.csv`
- `wind_terrain_grid_metadata.json`

| Field | Type | Description |
|---|---|---|
| grid_id | string | Grid cell identifier. |
| latitude | float | Cell latitude. |
| longitude | float | Cell longitude. |
| timestamp_utc | ISO 8601 UTC / null | Normalized timestamp. |
| timestamp_raw | string | Original timestamp. |
| wind_speed_kmh | float | Wind speed. |
| wind_bearing_deg | float | Wind bearing degrees. |
| terrain_slope_deg | float | Terrain slope degrees. |
| fuel_dryness_index | float | Fuel dryness index. |
| source_file | string | Raw source filename. |
| source_row_number | int | Row number in raw file. |
| is_valid | bool | Timestamp parse validity. |

## Caveats

- Organizer/simulated demo data; not live operational feeds.
- Wind grid bbox does not cover DEPOT-TIZI/TARF latitudes; code must handle out-of-coverage explicitly.
- Confidence score is ordinal, not calibrated probability.
- Geofences/depots are demo/provisional, not verified operational infrastructure.
