# Data inventory

## Team handoff

Read first: `../DATA_READINESS_HANDOFF.md`  
Machine-readable validation: `../DATA_QUALITY/DATA_READINESS_REPORT.json`

## Ready / usable datasets

### NASA FIRMS active fire detections (processed, ready)
| Item | Value |
|---|---|
| Raw | `data/01_RAW_DATA/01_NASA_FIRMS/<product>/` |
| Processed | `data/02_PROCESSED_DATA/SATELLITE/NASA_FIRMS/<product>/` |
| Products | MODIS, VIIRS_NOAA20, VIIRS_NOAA21, VIIRS_SNPP |
| Format | Normalized gzip CSV + metadata JSON |
| Use | Direct for historical/archive detection context. Not confirmed wildfires. |

### ECMWF ERA5 hourly grid (processed, ready)
| Item | Value |
|---|---|
| Raw | `data/01_RAW_DATA/04_WEATHER/ERA5/2025-08/` (GRIB gitignored) |
| Processed | `data/02_PROCESSED_DATA/WEATHER/ERA5/2025-08/` |
| Coverage | 2025-08, Algeria bbox, 0.25°, 744 timesteps, 4,687,200 rows |
| Format | Normalized gzip CSV + metadata JSON |
| Use | Direct for historical reanalysis weather. Not forecast. |

### NASA POWER point weather (sample only)
| Item | Value |
|---|---|
| Raw | `data/01_RAW_DATA/04_WEATHER/NASA_POWER/HOURLY/` |
| Processed | `data/02_PROCESSED_DATA/WEATHER/HISTORICAL/` |
| Coverage | 1 point, 2024-01-01 to 2024-01-02 |
| Use | Schema/sample only; not sufficient coverage. |

### Organizer track2_earthwatch (normalized, ready with caveats)
| Item | Value |
|---|---|
| Raw | `data/01_RAW_DATA/08_ORGANIZER_DATA/TRACK2_EARTHWATCH/` (immutable) |
| Processed | `data/02_PROCESSED_DATA/ORGANIZER/TRACK2_EARTHWATCH/` |
| Files | FIRMS detections, EONET curated events, geofences, UAV depots, wind/terrain grid |
| Use | Direct for MVP demo, with caveats below. |

## Organizer caveats (must handle in code)

- **FIRMS organizer**: 15,205 raw -> 15,200 clean, 5 rejected. Mixed timestamp/confidence formats normalized; confidence score is ordinal, not probability.
- **Wind grid**: does not cover DEPOT-TIZI (36.7118,4.0459) or DEPOT-TARF (36.7672,8.3138). Handle out-of-coverage explicitly; no silent guess.
- **Geofences**: 4 demo geofences only.
- **Depots**: simulation depots, `authorization_status=not_authorized_for_real_flight`.
- **EONET**: curated/simulated, not live NASA EONET.

### Geofabrik/OSM sample GeoPackage (ready as sample)
| Item | Value |
|---|---|
| Processed | `data/02_PROCESSED_DATA/GEOSPATIAL/GEOFABRIK/vigifeu_geofabrik_sample.gpkg` |
| Coverage | Algiers bbox sample only (min_lon=3.05, min_lat=36.75, max_lon=3.09, max_lat=36.79) |
| Contents | 10 layers, 9,315 features, EPSG:4326 |
| Licence | ODbL 1.0, © OpenStreetMap contributors |
| Use | Direct for dev/testing; not full Algeria coverage. |

## Not ready / unavailable locally

| Dataset | Status | Notes |
|---|---|---|
| Geofabrik full Algeria PBF/GPKG | Not ready locally | Only sample GPKG present; full extract not on this machine. |
| DEM / land cover / population / WDPA / admin boundaries / forecast weather | Not collected | No further collection. Code must expose unavailable/assumed state, not fake data. |

## Removed empty placeholders

Empty uncollected data folders and `.gitkeep` placeholders were removed to keep the data tree clean and aligned with collected+organizer-only scope.
