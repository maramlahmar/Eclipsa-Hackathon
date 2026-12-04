# Data Contracts (Team Integration)

**Purpose:** single source of truth for data fields the team codes against.  
**Rule:** code reads from **processed/normalized** files only, never raw. If a field is missing, handle as `null/unknown/unavailable` - do not invent values.

> **NASA DATA NOT USED:** NASA FIRMS archive, ERA5, and NASA POWER are present in repo but **must not be integrated**. Use only Organizer track2_earthwatch + Geofabrik sample.

## Global conventions

| Convention | Value |
|---|---|
| CRS / coordinates | WGS84. Latitude `-90..90`, longitude `-180..180`. GeoJSON uses `[lon, lat]` order. |
| Timestamps | ISO 8601 UTC, `YYYY-MM-DDTHH:MM:SSZ` (or source precision). Never mix local time into analysis. |
| Nulls | Missing/unknown = `null` (JSON) or empty field only where documented in CSV; **never use 0 as missing**. |
| Booleans | `true/false` in JSON; `True/False` or `1/0` only if explicitly documented (prefer true/false). |
| IDs | Treat as strings. Do not assume numeric. |
| Source traceability | Keep `source_file`/`source_product`/metadata `raw_file.sha256` when joining or debugging. |
| Confidence | Ordinal indicator only unless explicitly stated. **Never present as calibrated probability**. |
| Simulated/organizer data | Must carry provenance; do not label as live operational feed. |

## 1) Organizer FIRMS detections (PRIMARY for MVP demo)

**File:** `data/02_PROCESSED_DATA/ORGANIZER/TRACK2_EARTHWATCH/firms_thermal_detections_normalized.csv`  
**Rejected:** `.../firms_thermal_detections_rejected.csv` (same schema)  
**Metadata:** `.../firms_thermal_detections_metadata.json`

| Field | Type | Nullable | Allowed / format | Description |
|---|---:|:---:|---|---|
| `detection_id` | string | no | e.g. `FIRMS-NSE-02341` | Unique organizer detection id. Primary key for this file. |
| `acq_datetime_utc` | string | no (clean) | ISO 8601 UTC `...Z` | Normalized acquisition timestamp. |
| `acq_time_raw` | string | no | original | Raw timestamp as received (unix/ISO/local-like). Debug only. |
| `latitude` | float | no (clean) | -90..90 | WGS84 latitude. |
| `longitude` | float | no (clean) | -180..180 | WGS84 longitude. |
| `frp_mw` | float | yes | >=0 expected | Fire Radiative Power MW. Validate; negative/invalid flagged. |
| `confidence_raw` | string | yes | original | Original confidence (`high`, `40`, empty, etc.). |
| `confidence_class` | string | no | `low|nominal|high|unknown` | Normalized class. |
| `confidence_score` | int | yes | 0-100 ordinal or null | Ordinal mapping only. **Not probability**. |
| `satellite` | string | yes | e.g. `MODIS_TERRA`, `VIIRS_NOAA20` | Source platform/sensor label. |
| `daynight` | string | yes | `D|N` | Day/night flag. |
| `source_file` | string | no | filename | Raw immutable source file. |
| `source_row_number` | int | no | >=2 | Row in raw CSV. |
| `is_valid` | bool | no | true/false | Clean file=true; rejected file=false. |
| `quality_flags` | JSON string | no | `[]` or `["..."]` | Parse as JSON. Flags: `invalid_coordinates`, `latitude_out_of_range`, `longitude_out_of_range`, `frp_nonfinite`, `negative_frp`, `frp_unparseable`, `confidence_missing`, `timestamp_unparseable`. |

**Do not confuse with NASA FIRMS archive schema** (different columns/product semantics).

## 2) NASA FIRMS archive detections (historical context)

**Files:** `data/02_PROCESSED_DATA/SATELLITE/NASA_FIRMS/<PRODUCT>/nasa_firms_<product>_normalized.csv.gz`  
**Metadata:** `.../nasa_firms_<product>_metadata.json`

| Field | Type | Nullable | Allowed / format | Description |
|---|---:|:---:|---|---|
| `detection_id` | string | no | 16-hex | Stable fingerprint of raw detection. |
| `product` | string | no | `MODIS|VIIRS_NOAA20|VIIRS_NOAA21|VIIRS_SNPP` | FIRMS product. |
| `acq_datetime_utc` | string | no | ISO 8601 UTC | Acquisition datetime. |
| `acq_date` | string | no | `YYYY-MM-DD` | UTC date. |
| `acq_time_utc` | string | no | `HHMM` | UTC time. |
| `latitude`, `longitude` | float | no | WGS84 | Location. |
| `satellite` | string | no |  | Platform. |
| `instrument` | string | no |  | Sensor. |
| `confidence_raw` | string | no | original | Raw confidence. |
| `confidence_scale` | string | no | `modis_0_100|viirs_l_n_h` | Scale type. |
| `confidence_score` | int | no | 0-100 ordinal | Ordinal; not probability. |
| `confidence_class` | string | no | `low|nominal|high|unknown` | Normalized class. |
| `brightness_k` | float | yes | K | Brightness temperature. |
| `bright_t31_k` | float | yes | K | 31µm brightness (MODIS). |
| `frp_mw` | float | yes | MW | Fire Radiative Power. |
| `scan_km` | float | yes | km | Pixel scan size. |
| `track_km` | float | yes | km | Pixel track size. |
| `daynight` | string | no | `D|N` | Day/night. |
| `fire_type_code` | int | yes |  | FIRMS type code. |
| `fire_type_label` | string | no |  | Normalized label. |
| `is_presumed_vegetation_fire` | bool | no |  | True when type==0. |
| `firms_version` | string | yes |  | FIRMS processing version. |
| `source_product` | string | no |  | Original product code. |

## 3) Organizer EONET curated events

**File:** `data/02_PROCESSED_DATA/ORGANIZER/TRACK2_EARTHWATCH/eonet_curated_events_normalized.json`

Top-level: `{"title": string, "events": Event[]}`

| Field | Type | Nullable | Description |
|---|---:|:---:|---|
| `events[].id` | string | no | Event id. |
| `events[].title` | string | no | Event title. |
| `events[].categories` | array<object> | no | Original categories objects (`id`,`title`). |
| `events[].category_ids` | array<string> | no | Flattened category ids. |
| `events[].category_titles` | array<string> | no | Flattened category titles. |
| `events[].geometry` | array<Geometry> | no | Geometry items. |
| `events[].source_file` | string | no | Raw source. |
| `events[].is_simulated_or_curated` | bool | no | Always true for this dataset. |

Geometry item:

| Field | Type | Nullable | Description |
|---|---:|:---:|---|
| `date_utc` | string | yes | Normalized UTC ISO. |
| `date_raw` | string | yes | Original date. |
| `type` | string | no | `Point` or `Polygon` (as provided). |
| `coordinates` | array | no | GeoJSON-style coordinates as provided. |

## 4) Organizer geofences

**File:** `data/02_PROCESSED_DATA/ORGANIZER/TRACK2_EARTHWATCH/geofences_normalized.geojson`  
GeoJSON FeatureCollection, EPSG:4326.

Feature properties:

| Field | Type | Nullable | Description |
|---|---:|:---:|---|
| `zone_id` | string | no | Geofence id. |
| `name` | string | no | Name. |
| `category` | string | no | e.g. `Forest`, `Hospital_Town`. |
| `priority` | string | no | e.g. `CRITICAL`, `HIGH`. |
| `source_file` | string | no | Raw source. |
| `source_format` | string | no | `lat_lon_pairs`. |
| `verification_status` | string | no | `organizer_provided_unverified`. |
| `is_valid` | bool | no | Geometry validity flag. |

Geometry: `Polygon`, coordinates `[ [ [lon,lat], ... ] ]`.

## 5) Organizer UAV depots

**File:** `data/02_PROCESSED_DATA/ORGANIZER/TRACK2_EARTHWATCH/uav_depots_normalized.json`

`{"depots": Depot[]}`

| Field | Type | Nullable | Description |
|---|---:|:---:|---|
| `depot_id` | string | no | e.g. `DEPOT-TIZI`. |
| `name` | string | no | Depot name. |
| `latitude` | float | no | WGS84 lat. |
| `longitude` | float | no | WGS84 lon. |
| `uav_model` | string | no | `Atlas-Recon-X1`. |
| `max_battery_min` | number | no | Simulation endurance. |
| `cruise_airspeed_kmh` | number | no | Simulation cruise speed. |
| `sensor_swath_m` | number | no | Simulation swath. |
| `max_safe_wind_kmh` | number | no | Simulation max wind. |
| `mandatory_rtb_reserve_pct` | number | no | Return reserve %. |
| `source_file` | string | no | Raw source. |
| `coordinate_confidence` | string | no | `organizer_provided_unverified`. |
| `availability_status` | string | no | `unknown` (do not assume available). |
| `authorization_status` | string | no | `not_authorized_for_real_flight`. |
| `is_simulation_depot` | bool | no | true. |

## 6) Organizer wind/terrain grid

**File:** `data/02_PROCESSED_DATA/ORGANIZER/TRACK2_EARTHWATCH/wind_terrain_grid_normalized.csv`  
**Metadata:** `.../wind_terrain_grid_metadata.json` (includes `depot_coverage`).

| Field | Type | Nullable | Description |
|---|---:|:---:|---|
| `grid_id` | string | no | Grid id. |
| `latitude` | float | no | Cell lat. |
| `longitude` | float | no | Cell lon. |
| `timestamp_utc` | string | yes | Normalized UTC ISO. |
| `timestamp_raw` | string | no | Original timestamp. |
| `wind_speed_kmh` | float | yes | Wind speed km/h. |
| `wind_bearing_deg` | float | yes | Bearing degrees. |
| `terrain_slope_deg` | float | yes | Slope degrees. |
| `fuel_dryness_index` | float | yes | Fuel dryness index. |
| `source_file` | string | no | Raw source. |
| `source_row_number` | int | no | Raw row. |
| `is_valid` | bool | no | Timestamp parse validity. |

**Critical:** both depots are outside wind grid bbox (max lat 36.6; depots ~36.71/36.77). Code must return out-of-coverage/unknown; no silent extrapolation.

## 7) ERA5 hourly grid (processed)

**File:** `data/02_PROCESSED_DATA/WEATHER/ERA5/2025-08/era5_hourly_grid_2025-08_normalized.csv.gz`  
**Metadata:** `.../era5_hourly_grid_2025-08_metadata.json`

| Field | Type | Nullable | Unit | Description |
|---|---:|:---:|---|---|
| `timestamp_utc` | string | no | UTC | Valid time; precip is hour ending at timestamp. |
| `latitude` | float | no | deg | Grid cell lat. |
| `longitude` | float | no | deg | Grid cell lon. |
| `temperature_c` | float | yes | °C | 2m temp. |
| `wind_u_ms` | float | yes | m/s | 10m U. |
| `wind_v_ms` | float | yes | m/s | 10m V. |
| `wind_speed_ms` | float | yes | m/s | Derived speed. |
| `wind_direction_degrees` | float | yes | deg | Direction wind comes FROM, 0-360; null if speed 0. |
| `precipitation_mm` | float | yes | mm/hr | Hour accumulation ending at timestamp. |

## 8) NASA POWER (sample only)

**File:** `data/02_PROCESSED_DATA/WEATHER/HISTORICAL/nasa_power_hourly_normalized_*.json`  
Use as schema/sample only, not sufficient coverage.

## 9) Geofabrik/OSM sample GeoPackage (Algiers bbox, dev sample)

**File:** `data/02_PROCESSED_DATA/GEOSPATIAL/GEOFABRIK/vigifeu_geofabrik_sample.gpkg`  
**README:** `.../vigifeu_geofabrik_sample_README.md`  
**CRS:** EPSG:4326. **Coverage:** sample bbox only (min_lon=3.05, min_lat=36.75, max_lon=3.09, max_lat=36.79), 9,315 features. **Not full Algeria.**

Layers (same attribute schema):

| Layer | Geometry | Count |
|---|---|---:|
| `roads` | LINESTRING | 2932 |
| `buildings` | MULTIPOLYGON | 6065 |
| `landuse_context` | MULTIPOLYGON | 126 |
| `forests_vegetation` | MULTIPOLYGON | 53 |
| `settlements` | POINT | 2 |
| `healthcare` | GEOMETRY | 104 |
| `emergency_services` | GEOMETRY | 18 |
| `air_transport` | GEOMETRY | 4 |
| `water_bodies` | MULTIPOLYGON | 8 |
| `waterways` | LINESTRING | 3 |

Common fields (all layers):

| Field | Type | Nullable | Description |
|---|---:|:---:|---|
| `fid` | int | no | Feature id. |
| `geom` | geometry | no | Layer geometry, EPSG:4326. |
| `category` | string | yes | Normalized category. |
| `osm_type` | string | yes | OSM element type. |
| `osm_id` | string/int | yes | OSM id. |
| `osm_way_id` | string/int | yes | OSM way id where applicable. |
| `name` | string | yes | Name. |
| `place` | string | yes | Place tag. |
| `amenity` | string | yes | Amenity tag. |
| `healthcare` | string | yes | Healthcare tag. |
| `emergency` | string | yes | Emergency tag. |
| `landuse` | string | yes | Landuse tag. |
| `natural` | string | yes | Natural tag. |
| `highway` | string | yes | Highway tag. |
| `aeroway` | string | yes | Aeroway tag. |
| `waterway` | string | yes | Waterway tag. |
| `water` | string | yes | Water tag. |
| `boundary` | string | yes | Boundary tag. |
| `leisure` | string | yes | Leisure tag. |
| `protect_class` | string | yes | Protection class. |
| `protection_title` | string | yes | Protection title. |
| `building` | string | yes | Building tag. |
| `fclass` | string | yes | Feature class. |
| `ref` | string | yes | Reference. |
| `operator` | string | yes | Operator. |
| `geometry_type` | string | yes | Geometry type label. |
| `geometry_repaired` | bool/int | yes | Repair flag. |
| `algeria_bbox_intersects` | bool/int | yes | BBox filter flag. |
| `source_layer` | string | yes | Source layer. |
| `source_file` | string | yes | Source file. |
| `source_crs` | string | yes | Source CRS. |
| `source_date` | string | yes | Source date. |
| `osm_tags` | string/json | yes | Additional OSM tags. |
| `data_source` | string | yes | Data source/provenance. |
| `processed_at_utc` | string | yes | Processing timestamp. |
| `attribution` | string | yes | ODbL / © OpenStreetMap contributors. |

**Caveats:** sample only, not full Algeria; OSM completeness is not guaranteed; missing feature is not proof of absence; not for operational flight authorization.

## Integration rules (avoid team conflicts)

- **Never merge organizer FIRMS and NASA FIRMS archive into one table without a `source` column.** They have different schemas.
- **Use normalized files only.** Raw files are for audit/rebuild.
- **Check metadata before use:** `is_partial`, `time_range`, `depot_coverage`, `flag_counts`.
- **Carry uncertainty:** `unknown`, `unavailable`, `out_of_coverage`, `not_authorized_for_real_flight` are valid states.
- **No data collection added.** Missing DEM/WorldCover/WorldPop/WDPA/real forecast/admin boundaries: expose as unavailable; do not fake.
