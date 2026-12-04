# Data dictionary: ERA5 hourly weather grid

## Normalised table

One row per **valid timestamp × grid cell**. Rows are sorted by
`timestamp_utc`, then `latitude`, then `longitude`.

| Field | Type | Unit | Meaning |
| --- | --- | --- | --- |
| `timestamp_utc` | datetime | UTC | Valid time of the field. For precipitation, the end of the accumulation hour. |
| `latitude` | float | decimal degrees | Grid-cell centre latitude, WGS84. |
| `longitude` | float | decimal degrees | Grid-cell centre longitude, WGS84. |
| `temperature_c` | float or null | °C | `t2m`, 2 metre temperature converted from kelvin. |
| `wind_u_ms` | float or null | m/s | `u10`, eastward 10 metre wind component. |
| `wind_v_ms` | float or null | m/s | `v10`, northward 10 metre wind component. |
| `wind_speed_ms` | float or null | m/s | `hypot(u10, v10)`. |
| `wind_direction_degrees` | float or null | degrees | Direction the wind comes **from**, clockwise from true north. Null when the speed is zero. |
| `precipitation_mm` | float or null | mm/hour | Precipitation accumulated over the hour ending at `timestamp_utc`, converted from metres. |

## Grid metadata

| Field | Meaning |
| --- | --- |
| `stats.grid.nx` | Number of longitude points. |
| `stats.grid.ny` | Number of latitude points. |
| `stats.grid.resolution_degrees` | Regular grid spacing in degrees. |
| `stats.grid.min_latitude` / `max_latitude` | Latitude bounds of cell centres. |
| `stats.grid.min_longitude` / `max_longitude` | Longitude bounds of cell centres. |

## Dataset metadata

| Field | Meaning |
| --- | --- |
| `schema_version` | Metadata schema version. |
| `source` | Always `ERA5`. |
| `dataset` | Always `hourly_weather_grid`. |
| `period` | Calendar month covered, `YYYY-MM`. |
| `temporal_classification` | Always `historical_reanalysis`. |
| `is_operational` | Always `false`. |
| `is_forecast` | Always `false`. |
| `requires_human_review` | Always `false` for this deterministic normalisation. |
| `raw_file.path` | Raw GRIB path relative to the data root. |
| `raw_file.sha256` | SHA-256 of the raw GRIB file. |
| `raw_file.size_bytes` | Raw GRIB size in bytes. |
| `raw_file.modified_at_utc` | Raw file modification time in UTC. |
| `raw_file.period` | Period inferred for the raw file. |
| `processed_file.path` | Normalised gzip CSV path relative to the data root. |
| `processed_file.sha256` | SHA-256 of the gzip CSV. |
| `processed_file.size_bytes` | Gzip CSV size in bytes. |
| `processed_file.generated_at_utc` | Generation time in UTC. |
| `stats.timesteps` | Number of hourly valid times. |
| `stats.grid_points` | Number of grid cells per timestep. |
| `stats.rows_written` | Total rows in the table (`timesteps × grid_points`). |
| `stats.is_partial` | True when `--limit` restricted the run. |
| `stats.variables` | Source GRIB short names used. |
| `stats.missing_values` | Per-column null counts. |
| `stats.value_ranges` | Per-column minimum and maximum over non-null values. |
| `stats.negative_precipitation_values` | Count of negative precipitation values (expected to be 0). |
| `stats.temporal_range` | First and last valid timestamp in UTC. |
| `stats.grid` | Grid definition (see above). |
| `columns` | Per-column unit and description. |
| `notes` | Data-nature, limitation and attribution notes. |
| `generated_at_utc` | Metadata generation time in UTC. |

## Missing-value semantics

- Non-finite values and ECMWF sentinel values above `1e30` are converted to
  null.
- Zero is a valid value and is preserved (for example `0.0` mm of rain).
- Missing values are never replaced with zero.
- `wind_direction_degrees` is null when `wind_speed_ms` is zero because a calm
  wind has no direction.
- Raw GRIB files are never modified; null handling happens only in the
  normalised output.

## Timestamp semantics

- `timestamp_utc` is the ERA5 valid time, in UTC.
- `t2m`, `u10` and `v10` are instantaneous values for that hour.
- `tp` is the accumulation over the hour **ending** at `timestamp_utc`.
- Retrieval or processing times are metadata only and are never mixed with
  valid times.

## Temporal classification

| Value | Meaning |
| --- | --- |
| `historical_reanalysis` | Modelled historical estimate from the ERA5 reanalysis. |

ERA5 does not provide future forecasts through this integration. The dataset
must not be described as a forecast or as live telemetry.
