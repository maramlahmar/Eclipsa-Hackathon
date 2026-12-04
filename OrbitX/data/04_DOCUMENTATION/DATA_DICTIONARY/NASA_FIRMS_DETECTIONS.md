# Data dictionary: NASA FIRMS normalised detections

## Normalised detection table

One row per satellite thermal detection, written to
`nasa_firms_<product>_normalized.csv.gz`.

| Field | Type | Unit | Meaning |
| --- | --- | --- | --- |
| `detection_id` | string (16 hex) | — | Stable fingerprint of the raw detection. |
| `product` | string | — | FIRMS product code (`MODIS`, `VIIRS_NOAA20`, …). |
| `acq_datetime_utc` | datetime | ISO 8601 UTC | `acq_date` + `acq_time` converted to a timestamp. |
| `acq_date` | date | `YYYY-MM-DD` | Original FIRMS acquisition date (UTC). |
| `acq_time_utc` | string | `HHMM` | Original FIRMS acquisition time (UTC), zero-padded. |
| `latitude` | float | decimal degrees | WGS84 latitude. |
| `longitude` | float | decimal degrees | WGS84 longitude. |
| `satellite` | string | — | Platform code from FIRMS (`Terra`, `Aqua`, `N20`, `N21`, `SNPP`). |
| `instrument` | string | — | Sensor code from FIRMS. |
| `confidence_raw` | string | — | Confidence exactly as supplied (`26`, `l`, `n`, `h`, …). |
| `confidence_scale` | string | — | `modis_0_100` or `viirs_l_n_h`. |
| `confidence_score` | float or null | ordinal 0–100 | MODIS value, or VIIRS ordinal mapping `l=30`, `n=60`, `h=90`. Not a probability. |
| `confidence_class` | string | — | `low`, `nominal`, `high` or `unknown`. |
| `brightness_k` | float or null | K | Brightness temperature. |
| `bright_t31_k` | float or null | K | Brightness temperature at 31 µm. |
| `frp_mw` | float or null | MW | Fire Radiative Power. |
| `scan_km` | float or null | km | Along-scan pixel size at nadir. |
| `track_km` | float or null | km | Along-track pixel size at nadir. |
| `daynight` | string | — | `D` (daytime) or `N` (nighttime). |
| `fire_type_code` | integer or null | — | FIRMS `type` code. |
| `fire_type_label` | string | — | `presumed_vegetation_fire`, `active_volcano`, `other_static_land_source`, `offshore` or `unknown`. |
| `is_presumed_vegetation_fire` | boolean | — | True when `fire_type_code` is 0. |
| `firms_version` | string | — | FIRMS processing version. |
| `source_product` | string | — | Product code, repeated for downstream joins. |

## Confidence classes

| Scale | Low | Nominal | High |
| --- | --- | --- | --- |
| MODIS `modis_0_100` | `< 30` | `30 – 79` | `>= 80` |
| VIIRS `viirs_l_n_h` | `l` | `n` | `h` |

MODIS thresholds follow the FIRMS recommendation to treat values of 80 or above
as high confidence. VIIRS classes are ordinal, not probabilities.

## Metadata file

`nasa_firms_<product>_metadata.json` contains:

| Field | Meaning |
| --- | --- |
| `schema_version` | Metadata schema version. |
| `source` | Always `NASA_FIRMS`. |
| `dataset` | Always `fire_detections`. |
| `product` / `product_label` | FIRMS product and human-readable label. |
| `confidence_scale` | Confidence encoding for this product. |
| `is_operational` | Always `false`; this is an offline challenge dataset. |
| `requires_human_review` | Always `true`; detections are not confirmed fires. |
| `raw_file` | Raw path, SHA-256, size, modification time and product. |
| `processed_file` | Processed path, SHA-256, size and generation time. |
| `stats.rows_read` | Rows read from the raw CSV. |
| `stats.rows_written` | Rows in the processed output. |
| `stats.rows_rejected` | Rows rejected by validation. |
| `stats.duplicates_removed` | Exact and detection-ID duplicates removed. |
| `stats.is_partial` | True when `--limit` restricted the run. |
| `stats.rejected_reasons` | Counts by rejection reason. |
| `stats.date_range` | First and last acquisition date. |
| `stats.bounding_box` | Minimum and maximum latitude/longitude. |
| `stats.confidence_class_counts` | Counts by `low`/`nominal`/`high`/`unknown`. |
| `stats.daynight_counts` | Counts by `D`/`N`. |
| `stats.fire_type_counts` | Counts by fire-type label. |
| `stats.unexpected_confidence_values` | Values outside the expected encoding. |
| `columns` | Full column dictionary with units and descriptions. |
| `notes` | Data-nature, forecast, confidence and attribution notes. |
| `generated_at_utc` | When the processed file was written. |

## Missing-value semantics

- Empty or unparseable optional numeric fields become null.
- Zero is a valid measurement and is preserved.
- Missing values are never replaced with zero.
- Raw CSV files retain their original empty fields.

## Timestamp semantics

- `acq_datetime_utc` is the satellite acquisition time in UTC.
- `raw_file.modified_at_utc` is when the downloaded file was last modified on
  disk; it is not an observation timestamp.
- `generated_at_utc` is when the processed output was produced.

## Temporal classification

All rows are historical archive observations. The pipeline does not produce
forecasts and does not claim any row is live telemetry.
