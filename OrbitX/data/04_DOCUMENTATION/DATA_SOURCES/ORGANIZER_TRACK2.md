# Data source: Organizer track2_earthwatch

## Files (immutable raw)

Located in `data/01_RAW_DATA/08_ORGANIZER_DATA/TRACK2_EARTHWATCH/`:

| File | SHA-256 | Rows/Items | Role |
|---|---|---:|---|
| `firms_thermal_detections_15000.csv` | `9e3ebf6e39916212370f6a6a8a005f1bedac62c47b7452a8450983a77c0ba043` | 15,205 | Organizer thermal detections for P01/P03 demo. |
| `eonet_curated_events_5000.json` | `3e84a33d5e23b2fe62206c4e0838152377e66fa6d72a6bb7dcc79f972f5eec91` | 5,000 | Curated EONET-like events for context/demo. |
| `geofences_and_uav_depots.json` | `12a6ae79e7621231d7bf009a35eb43d4fc8359c8589b07e052e87269716d4445` | 4 geofences, 2 depots | P02/P03/P04 demo geofences and simulation depots. |
| `wind_and_terrain_grid_6000.csv` | `8ab6e97ec507bd87ab80e7ea8eb73ad4c2397ee4d21a63c17bcd4564d97e4a37` | 6,000 | P02/P04/P05/P06 simulated wind/terrain/fuel grid. |

## Provenance

- Received as `track2_earthwatch.zip` (organizer-provided challenge package).
- Raw files are preserved unchanged.
- Normalized outputs are in `data/02_PROCESSED_DATA/ORGANIZER/TRACK2_EARTHWATCH/` with metadata and validation reports.

## Known quality issues (handled in normalization)

- FIRMS `acq_time` had mixed formats (unix, `YYYY-MM-DD HH:MM`, ISO Z) -> normalized to `acq_datetime_utc`.
- FIRMS confidence mixed text/numeric/missing -> normalized to `confidence_raw/class/score` (ordinal).
- FIRMS had 5 invalid coordinate/timestamp rows -> moved to rejected file, not silently dropped.
- Wind grid timestamps mixed formats -> normalized to `timestamp_utc`.
- Wind grid bbox does not cover DEPOT-TIZI/TARF latitudes -> flagged in metadata; code must handle explicitly.
- Geofences/depots are demo/provisional, not verified operational infrastructure.

## Use limitations

- Demo/simulation dataset. Do not present as live telemetry, live EONET feed, or authorized operational data.
- Do not invent missing external context (DEM, real forecast, population, protected areas) from these files.
