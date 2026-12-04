# Data Guide for P01–P06 (What to use, what to know)

**Rule:** Use only `data/02_PROCESSED_DATA/` files. Do **not** clean/format/process data. Follow `DATA_CONTRACTS.md` for field names/types.

## Quick map: which P uses which data

| Module | Purpose | Use these datasets | Key fields to read | Must-know caveats |
|---|---|---|---|---|
| **P01 FireFingerprint** | Investigate thermal anomaly / 4 hypotheses | `ORGANIZER/TRACK2_EARTHWATCH/firms_thermal_detections_normalized.csv`, `eonet_curated_events_normalized.json`, `GEOSPATIAL/GEOFABRIK/vigifeu_geofabrik_sample.gpkg` (forests/landuse/settlements), optional historical `SATELLITE/NASA_FIRMS/*` | `detection_id, acq_datetime_utc, latitude, longitude, frp_mw, confidence_raw/class/score, satellite, daynight, quality_flags`; EONET `id,title,category_ids,geometry,date_utc` | Organizer FIRMS has 5 rejected rows (see rejected file, don’t use). Confidence score is **ordinal, not probability**. EONET is curated/simulated, not live. Geofabrik is Algiers-bbox sample only. Missing land cover/industrial recurrence = `unknown`, don’t infer. |
| **P02 FireFuture** | 1h/3h/6h spread + threatened areas | `ORGANIZER/.../wind_terrain_grid_normalized.csv`, `ORGANIZER/.../geofences_normalized.geojson`, `ERA5/2025-08/era5_hourly_grid_2025-08_normalized.csv.gz` (historical context), Geofabrik sample (roads/buildings/water/forests) | Wind grid: `timestamp_utc, latitude, longitude, wind_speed_kmh, wind_bearing_deg, terrain_slope_deg, fuel_dryness_index`; Geofences: `zone_id,name,category,priority,geometry`; ERA5: `wind_u_ms,wind_v_ms,wind_speed_ms,wind_direction_degrees,temperature_c,precipitation_mm` | Wind grid is simulation/demo, not real forecast. Wind grid **does not cover DEPOT-TIZI/TARF latitudes**. ERA5 is historical reanalysis, not forecast. Only 4 demo geofences. No DEM/WorldPop/WDPA - report unavailable. |
| **P03 Alert Brain** | Event-driven alerts, dedup, history | P01/P02 outputs + `geofences_normalized.geojson`, organizer FIRMS/EONET as incident signals | Alert on material change: incident id, previous/new state, trigger, severity, timestamp, evidence. Use geofence `zone_id/category/priority`. | No duplicate alerts for unchanged observations. ETI alert only when ETI defensible; otherwise `unavailable`. Thresholds configurable and uncalibrated. |
| **P04 Drone Guardian** | Mission feasibility, depot selection, certificate | `ORGANIZER/.../uav_depots_normalized.json`, `ORGANIZER/.../wind_terrain_grid_normalized.csv`, Geofabrik sample (air_transport/roads/buildings/water_bodies) | Depot: `depot_id,name,latitude,longitude,uav_model,max_battery_min,cruise_airspeed_kmh,sensor_swath_m,max_safe_wind_kmh,mandatory_rtb_reserve_pct,authorization_status`; Wind: `wind_speed_kmh,wind_bearing_deg` | **Critical:** depots outside wind grid bbox - return `out_of_coverage/unknown` for wind, do not silently extrapolate. Depots are simulation only, `not_authorized_for_real_flight`. Atlas-Recon-X1 params are simulation profile. |
| **P05 SmartSweep** | Boustrophedon coverage + simulation | Target area (from geofence/incident polygon), UAV `sensor_swath_m` from depots/profile, Geofabrik sample (buildings/water/roads as context) | `sensor_swath_m`, overlap config, route spacing `S=W(1-o)`, coverage %, uncovered areas, telemetry `position,speed,battery,progress,coverage`. | Deterministic simulation only. Geofabrik sample is limited bbox - don’t claim national obstacle coverage. |
| **P06 Mission Autopilot** | Monitor, reassess, replan | P04/P05 services + mission telemetry + wind/incident updates | Triggers: material wind/battery/incident change. Outputs: `continue|replan|return_to_base|do_not_launch`, reason, timestamp, old/new state. | Rule-based safety first. AI optional and cannot override hard constraints. All injected crisis events labeled `SIMULATED`. |

## Dataset-by-dataset “what to know”

| Dataset | Path | Use as | Do not |
|---|---|---|---|
| Organizer FIRMS normalized | `02_PROCESSED_DATA/ORGANIZER/TRACK2_EARTHWATCH/firms_thermal_detections_normalized.csv` | Main MVP thermal detections | Don’t use rejected rows as valid; don’t treat confidence score as probability; don’t mix schema with NASA FIRMS archive without `source`. |
| Organizer EONET normalized | `.../eonet_curated_events_normalized.json` | Curated context/events | Don’t present as live NASA EONET. |
| Organizer geofences | `.../geofences_normalized.geojson` | Demo protected zones | Don’t claim national protected-area coverage (only 4 zones). |
| Organizer UAV depots | `.../uav_depots_normalized.json` | Simulation depots | Don’t treat as authorized real UAV bases. |
| Organizer wind/terrain grid | `.../wind_terrain_grid_normalized.csv` | Simulation weather/terrain/fuel | Don’t silently extrapolate outside bbox; don’t present as real forecast/station data. |
| NASA FIRMS archive processed | `02_PROCESSED_DATA/SATELLITE/NASA_FIRMS/<PRODUCT>/...csv.gz` | Historical context/validation | Don’t treat detections as confirmed wildfires. |
| ERA5 2025-08 processed | `02_PROCESSED_DATA/WEATHER/ERA5/2025-08/...csv.gz` | Historical weather grid | Don’t present as forecast or live telemetry. |
| Geofabrik sample GPKG | `02_PROCESSED_DATA/GEOSPATIAL/GEOFABRIK/vigifeu_geofabrik_sample.gpkg` | Local OSM context (Algiers sample) | Don’t claim full Algeria coverage; missing OSM feature ≠ real absence. |
| NASA POWER sample | `02_PROCESSED_DATA/WEATHER/HISTORICAL/...json` | Schema/reference only | Don’t use as project coverage. |

## Where to read

- **Field names/types:** `data/04_DOCUMENTATION/DATA_CONTRACTS.md`
- **Readiness/caveats:** `data/04_DOCUMENTATION/DATA_READINESS_HANDOFF.md`
- **Validation:** `data/04_DOCUMENTATION/DATA_QUALITY/DATA_READINESS_REPORT.json`

## Golden rules for team

1. **Processed only** - no raw, no cleaning, no formatting.
2. **Unknown is valid** - use `unknown/unavailable/out_of_coverage`, never fake.
3. **Provenance visible** - keep source/source_file; label simulated/curated data.
4. **Safety first** - P04/P06 hard constraints are not overridden by AI.
5. **No extra data collection** - missing external datasets must be shown as unavailable.