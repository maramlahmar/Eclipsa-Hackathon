# Processed organizer data - track2_earthwatch

Code-ready normalized outputs derived from immutable raw files in:
`data/01_RAW_DATA/08_ORGANIZER_DATA/TRACK2_EARTHWATCH/`

## Files

| File | Use |
|---|---|
| `firms_thermal_detections_normalized.csv` | Clean thermal detections for P01/P03. |
| `firms_thermal_detections_rejected.csv` | Invalid rows quarantined during normalization. |
| `firms_thermal_detections_metadata.json` | Provenance, counts, flags. |
| `eonet_curated_events_normalized.json` | Normalized curated events. |
| `eonet_curated_events_metadata.json` | Provenance/counts. |
| `geofences_normalized.geojson` | 4 demo geofences, EPSG:4326. |
| `uav_depots_normalized.json` | 2 simulation depots. |
| `geofences_uav_depots_metadata.json` | Provenance/counts. |
| `wind_terrain_grid_normalized.csv` | Normalized wind/terrain/fuel grid. |
| `wind_terrain_grid_metadata.json` | Provenance, bbox, depot coverage warning. |

## Critical caveats

- Wind grid does **not** cover DEPOT-TIZI/TARF latitudes. Handle out-of-coverage explicitly.
- FIRMS confidence score is ordinal, not calibrated probability.
- Organizer data is demo/simulated/provisional, not live operational data.

Start here: `data/04_DOCUMENTATION/DATA_READINESS_HANDOFF.md`
