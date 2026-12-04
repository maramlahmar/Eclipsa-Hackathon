# Data Readiness Handoff (Team Start Here)

Generated: 2026-12-04 (data-prep pass)  
Scope: **data only**. No backend/frontend/module implementation.

**P01-P06 data map:** `DATA_GUIDE_P01_P06.md` — which module uses which dataset/fields.  
**Field contracts (all attributes):** `DATA_CONTRACTS.md` — use this as the schema source of truth to avoid integration conflicts.

## Use these datasets directly

| Dataset | Path | Format | Status | Notes |
|---|---|---|---|---|
| NASA FIRMS archive (normalized) | `data/02_PROCESSED_DATA/SATELLITE/NASA_FIRMS/<PRODUCT>/nasa_firms_<product>_normalized.csv.gz` | gzip CSV + metadata JSON | **Ready** | 4 products: MODIS, VIIRS_NOAA20, VIIRS_NOAA21, VIIRS_SNPP. Historical detections, not confirmed wildfires. |
| ERA5 hourly weather grid (normalized) | `data/02_PROCESSED_DATA/WEATHER/ERA5/2025-08/era5_hourly_grid_2025-08_normalized.csv.gz` | gzip CSV + metadata JSON | **Ready** | 744 hourly steps, 75x84 grid, Algeria bbox, 2025-08. Historical reanalysis, not forecast. |
| NASA POWER point weather (normalized) | `data/02_PROCESSED_DATA/WEATHER/HISTORICAL/nasa_power_hourly_normalized_*.json` | JSON | **Sample only** | 1 point / 2 days. Schema usable, coverage not sufficient for full project. |
| Organizer FIRMS detections (normalized) | `data/02_PROCESSED_DATA/ORGANIZER/TRACK2_EARTHWATCH/firms_thermal_detections_normalized.csv` | CSV + metadata JSON | **Ready with caveats** | 15,200 valid / 5 rejected. Mixed raw formats normalized; see quality flags. |
| Organizer EONET curated events (normalized) | `data/02_PROCESSED_DATA/ORGANIZER/TRACK2_EARTHWATCH/eonet_curated_events_normalized.json` | JSON + metadata JSON | **Ready with caveats** | 5,000 curated/simulated events; not live EONET. |
| Organizer geofences (normalized) | `data/02_PROCESSED_DATA/ORGANIZER/TRACK2_EARTHWATCH/geofences_normalized.geojson` | GeoJSON + metadata JSON | **Ready with caveats** | 4 demo geofences only. Coords converted to GeoJSON [lon,lat]. |
| Organizer UAV depots (normalized) | `data/02_PROCESSED_DATA/ORGANIZER/TRACK2_EARTHWATCH/uav_depots_normalized.json` | JSON + metadata JSON | **Ready with caveats** | 2 simulation depots, Atlas-Recon-X1. Not authorized real flight depots. |
| Organizer wind/terrain grid (normalized) | `data/02_PROCESSED_DATA/ORGANIZER/TRACK2_EARTHWATCH/wind_terrain_grid_normalized.csv` | CSV + metadata JSON | **Ready with caveats** | 6,000 rows, 473 timestamps. **Does not cover depot latitudes**. |
| Geofabrik OSM context (sample) | `data/02_PROCESSED_DATA/GEOSPATIAL/GEOFABRIK/vigifeu_geofabrik_sample.gpkg` | GeoPackage (EPSG:4326) | **Ready as sample** | Algiers bbox only (3.05,36.75,3.09,36.79), 10 layers, 9,315 features. Not full Algeria. ODbL/©OSM. |

## Do not use directly / not ready

| Dataset | Path | Status | Reason |
|---|---|---|---|
| Geofabrik/OSM full Algeria | `data/01_RAW_DATA/06_GEOFABRIK/` | **Not ready locally** | Raw PBF/GPKG full extract not on this machine; no further collection. |
| Raw organizer files | `data/01_RAW_DATA/08_ORGANIZER_DATA/TRACK2_EARTHWATCH/` | **Raw only** | Keep immutable. Use normalized processed outputs for code. |
| NASA FIRMS raw archives | `data/01_RAW_DATA/01_NASA_FIRMS/` | **Raw only** | Use processed normalized outputs unless rebuilding. |
| ERA5 raw GRIB | `data/01_RAW_DATA/04_WEATHER/ERA5/` | **Raw only** | Use processed normalized output unless rebuilding. |

## Canonical contracts (code should read these)

### 1) Organizer FIRMS detections (normalized CSV)
File: `data/02_PROCESSED_DATA/ORGANIZER/TRACK2_EARTHWATCH/firms_thermal_detections_normalized.csv`

| Column | Type | Notes |
|---|---|---|
| `detection_id` | string | Organizer id. |
| `acq_datetime_utc` | ISO 8601 UTC | Normalized from mixed raw formats; raw preserved in `acq_time_raw`. |
| `acq_time_raw` | string | Original value. |
| `latitude`, `longitude` | float | WGS84. Invalid rows moved to rejected file. |
| `frp_mw` | float/null | Fire radiative power. |
| `confidence_raw` | string/null | Original confidence. |
| `confidence_class` | enum | `low|nominal|high|unknown`. |
| `confidence_score` | int/null | Ordinal only; **not calibrated probability**. |
| `satellite` | string | e.g. MODIS_TERRA, VIIRS_NOAA20. |
| `daynight` | string | `D`/`N`. |
| `source_file` | string | Raw file name. |
| `source_row_number` | int | 1-based row in raw CSV including header. |
| `is_valid` | bool | True in clean file. |
| `quality_flags` | JSON string | e.g. `confidence_missing`. |

Rejected rows: `firms_thermal_detections_rejected.csv` (same schema).

### 2) Organizer EONET events (normalized JSON)
File: `data/02_PROCESSED_DATA/ORGANIZER/TRACK2_EARTHWATCH/eonet_curated_events_normalized.json`

- Top-level: `{ "title": ..., "events": [...] }`
- Event: `id`, `title`, `categories`, `category_ids`, `category_titles`, `geometry[]`, `source_file`, `is_simulated_or_curated`
- Geometry item: `date_utc`, `date_raw`, `type` (`Point`/`Polygon`), `coordinates`

### 3) Organizer geofences (GeoJSON)
File: `data/02_PROCESSED_DATA/ORGANIZER/TRACK2_EARTHWATCH/geofences_normalized.geojson`

- FeatureCollection, EPSG:4326 lon/lat order.
- Properties: `zone_id`, `name`, `category`, `priority`, `source_file`, `source_format`, `verification_status`, `is_valid`.

### 4) Organizer UAV depots (JSON)
File: `data/02_PROCESSED_DATA/ORGANIZER/TRACK2_EARTHWATCH/uav_depots_normalized.json`

- `depots[]`: `depot_id`, `name`, `latitude`, `longitude`, `uav_model`, `max_battery_min`, `cruise_airspeed_kmh`, `sensor_swath_m`, `max_safe_wind_kmh`, `mandatory_rtb_reserve_pct`, `source_file`, `coordinate_confidence`, `availability_status`, `authorization_status`, `is_simulation_depot`.

### 5) Organizer wind/terrain grid (normalized CSV)
File: `data/02_PROCESSED_DATA/ORGANIZER/TRACK2_EARTHWATCH/wind_terrain_grid_normalized.csv`

| Column | Type | Notes |
|---|---|---|
| `grid_id` | string | |
| `latitude`, `longitude` | float | Grid point. |
| `timestamp_utc` | ISO 8601 UTC | Normalized from mixed raw formats. |
| `timestamp_raw` | string | Original. |
| `wind_speed_kmh` | float | |
| `wind_bearing_deg` | float | |
| `terrain_slope_deg` | float | |
| `fuel_dryness_index` | float | |
| `source_file` | string | |
| `source_row_number` | int | |
| `is_valid` | bool | |

## Critical caveats (must be handled in code/UI)

1. **Wind grid does not cover depots**: DEPOT-TIZI (36.7118,4.0459) and DEPOT-TARF (36.7672,8.3138) are outside wind grid bbox lat 31.0–36.6. Do not silently interpolate/extrapolate; return `wind_unavailable`/`out_of_coverage` and document assumption.
2. **Organizer FIRMS is simulation/demo data** and schema differs from NASA FIRMS archive. Do not mix blindly without source field.
3. **Confidence is ordinal, not probability**. Never display as calibrated likelihood.
4. **Geofences are only 4 demo zones**. Not national protected-area coverage.
5. **Depots are simulation depots**. `authorization_status=not_authorized_for_real_flight`.
6. **ERA5 is historical reanalysis, not forecast**. NASA POWER sample is tiny.
7. **Geofabrik is sample-only**. The GPKG covers an Algiers bbox only, not full Algeria. Missing OSM features are not proof of absence.

## Validation summary (organizer)

- FIRMS: 15,205 raw rows -> **15,200 clean**, **5 rejected** (invalid coordinates/timestamp parse issues). 607 confidence-missing rows kept with flag.
- EONET: 5,000 events normalized.
- Geofences: 4 normalized to GeoJSON.
- Depots: 2 normalized.
- Wind grid: 6,000 rows normalized; mixed timestamp formats normalized.

Detailed machine report: `data/04_DOCUMENTATION/DATA_QUALITY/DATA_READINESS_REPORT.json`.

## What the team should not wait for

No more data collection. Build against the normalized files above, and surface caveats/unknowns in UI and logic. Where PRD asks for external data we don’t have (DEM, WorldCover, WorldPop, WDPA, real forecast, admin boundaries), implement explicit “unavailable/assumed” handling - not fake data.
