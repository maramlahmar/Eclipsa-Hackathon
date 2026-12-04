# Data dictionary: NASA POWER hourly weather

## Normalised observation

| Field | Type | Unit | Meaning |
| --- | --- | --- | --- |
| `timestamp_utc` | datetime | UTC | Start of the observed hour, preserved from NASA POWER. |
| `temperature_c` | float or null | °C | `T2M`, temperature at 2 m above ground. |
| `relative_humidity_percent` | float or null | % | `RH2M`, relative humidity at 2 m. |
| `wind_speed_ms` | float or null | m/s | `WS10M`, wind speed at 10 m. |
| `wind_direction_degrees` | float or null | degrees | `WD10M`, direction wind comes **from**. |
| `precipitation_mm_per_hour` | float or null | mm/hour | `PRECTOTCORR`, corrected precipitation rate. |

## Series metadata

| Field | Meaning |
| --- | --- |
| `coordinates.latitude` | Requested latitude, validated to -90..90. |
| `coordinates.longitude` | Requested longitude, validated to -180..180. |
| `units` | Canonical units for each variable. |
| `source.source` | Always `NASA_POWER`. |
| `source.provider_name` | `NASA POWER`. |
| `source.endpoint` | Full request URL used for retrieval. |
| `source.api_name` / `source.api_version` | API identity from the response header. |
| `source.community` | NASA POWER community (`RE` by default). |
| `source.requested_parameters` | Requested NASA POWER parameter names. |
| `source.request_parameters` | Exact API query parameters used for retrieval (including `parameters`, `community`, coordinates, dates, `format` and `time-standard`). |
| `source.parameter_metadata` | Per-parameter API units, normalised units, long name, meaning, height and convention. |
| `source.data_sources` | Underlying NASA sources reported by the API (for example MERRA-2, POWER). |
| `source.time_standard` | `UTC`. |
| `source.fill_value` | Missing-value sentinel reported by the API (normally `-999.0`). |
| `source.requested_period` | Inclusive requested UTC dates. |
| `source.returned_period` | Period reported in the API header, when available. |
| `source.api_geometry` | Point geometry and site elevation returned by the API. |
| `source.processing_latency` | Explanation of the 2–3 day processing delay. |
| `source.data_nature` | Reminder that values are modelled/reanalysis estimates. |
| `source.attribution` | Attribution note. |
| `retrieval.retrieved_at_utc` | When the response was received, in UTC. |
| `retrieval.request_url` | URL used for the request. |
| `retrieval.status_code` | HTTP status (200 on success). |
| `data_classification` | `historical_estimate` or `most_recent_available_estimate`. |
| `is_forecast` | Always `false` for this integration. |
| `future_forecast_supported` | Always `false` for NASA POWER. |
| `forecast_limitation` | Explicit statement that NASA POWER is not a forecast source. |
| `observation_count` | Number of hourly observations. |
| `missing_value_counts` | Per-parameter count of missing values. |
| `latest_available_observation_at_utc` | Latest hour with at least one non-null value. |
| `raw_response_reference` | Raw JSON path, SHA-256, size and storage time. |
| `processed_output_reference` | Normalised JSON path, SHA-256, size and storage time. |

## Missing-value semantics

- NASA POWER `header.fill_value` (normally `-999.0`) is converted to `null`.
- Missing keys and JSON `null` values are converted to `null`.
- Zero is a valid measurement and is preserved (for example `0.0` mm/hour).
- Missing values are never replaced with zero.
- Raw files retain the original sentinel values; normalised files use `null`.

## Timestamp semantics

- Observation timestamps are the NASA POWER hourly timestamps (start of the
  hour), in UTC.
- Retrieval timestamps are when the integration received the response, in UTC.
- The two are never merged or substituted for each other.

## Temporal classification

| Value | Meaning |
| --- | --- |
| `historical_estimate` | Requested period is older than the recent window (default 3 days). |
| `most_recent_available_estimate` | Requested period is within the recent window; still historical/reanalysis, not live. |

Future forecast data is not produced by NASA POWER and is not represented by
this integration.
