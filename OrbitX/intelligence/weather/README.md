# NASA POWER historical hourly weather integration

This module provides reusable access to **historical hourly weather estimates**
from the NASA POWER point API. It is intentionally independent from the
fire-risk and UAV-feasibility calculations in P01, P02, P04 and P06.

> **NASA POWER does not provide future weather forecasts.**
> The newest available timestamps are *most recent available historical
> estimates*, not live current weather. NASA POWER meteorological data normally
> has a **2–3 day processing delay**. Missing values stay `null`; they are never
> replaced with zero.

## API endpoint

```
https://power.larc.nasa.gov/api/temporal/hourly/point
```

No API key is required for standard public NASA POWER requests.

Request parameters used by this integration:

| Parameter | Value |
| --- | --- |
| `parameters` | `T2M,RH2M,WS10M,WD10M,PRECTOTCORR` |
| `community` | `RE` |
| `longitude` | dynamic |
| `latitude` | dynamic |
| `start` | dynamic `YYYYMMDD` |
| `end` | dynamic `YYYYMMDD` |
| `format` | `JSON` |
| `time-standard` | `UTC` |

## Supported weather parameters

| NASA POWER parameter | Meaning | Normalised unit |
| --- | --- | --- |
| `T2M` | Temperature at 2 metres above ground | °C |
| `RH2M` | Relative humidity at 2 metres above ground | % |
| `WS10M` | Wind speed at 10 metres above ground | m/s |
| `WD10M` | Wind direction at 10 metres above ground | degrees |
| `PRECTOTCORR` | Corrected precipitation rate | mm/hour |

`WD10M` follows the **meteorological convention**: it is the direction the wind
comes **from**. A value of 270° means wind from the west.

## Module contents

| File | Responsibility |
| --- | --- |
| `api_connector.py` | Async `httpx` client, API request/response validation and error handling. |
| `schemas.py` | Pydantic models for coordinates, observations, series, units, source metadata and retrieval metadata. |
| `service.py` | Retrieval, normalisation, validation, source/retrieval metadata and storage orchestration. |
| `storage.py` | Separate raw and normalised JSON storage with stable-fingerprint de-duplication. |
| `settings.py` | Central configuration, environment overrides and limitation notes. |
| `exceptions.py` | Domain-specific connector and validation errors. |

## Retrieve data for arbitrary coordinates

```python
import asyncio
from datetime import date

from intelligence.weather import NasaPowerWeatherService

async def example():
    service = NasaPowerWeatherService()
    series = await service.get_hourly_weather(
        latitude=36.720566,      # any coordinate in -90..90
        longitude=3.029026,      # any coordinate in -180..180
        start=date(2024, 1, 1),  # inclusive UTC date
        end=date(2024, 1, 2),    # inclusive UTC date
    )

    print(series.retrieval.retrieved_at_utc)       # retrieval time (UTC)
    print(series.data_classification.value)        # historical / recent
    print(series.observations[0].timestamp_utc)    # observation time (UTC)
    print(series.observations[0].temperature_c)
    print(series.source.source)                    # NASA_POWER

asyncio.run(example())
```

Coordinates are never hard-coded in the connector or service. The coordinates
above are only examples.

## Historical date ranges

- Dates are inclusive and interpreted as UTC calendar dates.
- NASA POWER hourly data starts on **2001-01-01**.
- Dates after the current UTC date are rejected: NASA POWER cannot provide
  future forecasts.
- For recent dates, some hours may be missing because of the processing delay.
  Missing hours/values remain `null`.
- A series is classified as:
  - `historical_estimate` when the requested end date is older than the recent
    window (default 3 days); or
  - `most_recent_available_estimate` when the requested end date is inside that
    recent window.

## Run the integration test script

From the repository root (`OrbitX/`):

```bash
python scripts/fetch_nasa_power_weather.py
```

This uses the task coordinates by default (`36.720566, 3.029026`) and a safe
recent date range that allows for the 2–3 day processing delay. Specify any
other coordinates or historical range:

```bash
python scripts/fetch_nasa_power_weather.py \
  --latitude 34.0 --longitude 2.0 \
  --start 2023-07-01 --end 2023-07-03
```

The script prints coordinates, retrieval time, observation timestamps, all
requested weather values, the historical/forecast distinction, and the saved
file paths. It calls the real NASA POWER API; the API response is not
hard-coded.

## Run automated tests

The tests use mocked HTTP responses and never call NASA POWER.

```bash
python -m pip install pytest
python -m pytest intelligence/weather/tests -q
```

`pytest` is already listed in `backend/requirements.txt`; `httpx` and `pydantic`
are also existing project dependencies.

## Data storage

Raw and processed data are kept strictly separate:

```
data/
├── 01_RAW_DATA/
│   └── 04_WEATHER/
│       └── NASA_POWER/
│           └── HOURLY/
│               └── nasa_power_hourly_...json
├── 02_PROCESSED_DATA/
│   └── WEATHER/
│       └── HISTORICAL/
│           └── nasa_power_hourly_normalized_...json
└── 04_DOCUMENTATION/
    ├── DATA_SOURCES/
    ├── DATA_DICTIONARY/
    └── DATA_INVENTORY/
```

- The raw file contains the **exact original NASA POWER JSON response body**.
- The processed file contains the validated normalised series.
- File names include the retrieval date, coordinates and requested period.
- Raw responses are never overwritten.
- Identical raw responses are de-duplicated with a stable SHA-256 fingerprint
  that ignores volatile API processing-time metadata.
- The processed file references the raw file by path and SHA-256; it does not
  duplicate the original payload.
- Source, retrieval timestamp, coordinates, requested period, units, exact API
  query parameters, API version, fill value and data sources are recorded.

The data root defaults to `<repository>/data` and can be overridden with
`NASA_POWER_DATA_ROOT`.

## Configuration

Environment variables (all optional):

| Variable | Default |
| --- | --- |
| `NASA_POWER_BASE_URL` | `https://power.larc.nasa.gov` |
| `NASA_POWER_HOURLY_PATH` | `/api/temporal/hourly/point` |
| `NASA_POWER_COMMUNITY` | `RE` |
| `NASA_POWER_TIMEOUT_SECONDS` | `60` |
| `NASA_POWER_CONNECT_TIMEOUT_SECONDS` | `10` |
| `NASA_POWER_RECENT_WINDOW_DAYS` | `3` |
| `NASA_POWER_PARAMETERS` | `T2M,RH2M,WS10M,WD10M,PRECTOTCORR` |
| `NASA_POWER_DATA_ROOT` | `<repository>/data` |

No NASA POWER API key is required.

## Data-quality and interpretation limitations

1. `T2M` is temperature at **2 metres** above ground.
2. `RH2M` is relative humidity at **2 metres** above ground.
3. `WS10M` is wind speed at **10 metres** above ground.
4. `WD10M` is the direction the wind comes **from** (meteorological convention).
5. NASA POWER data is **not equivalent** to direct measurements from a local
   weather station; it is a modelled/reanalysis product at grid resolution.
6. NASA POWER historical data has a **2–3 day processing delay** for
   meteorological parameters.
7. Historical observations are **not future forecasts**.
8. Missing values remain `null`; they are never replaced by zero.
9. Observation timestamps and retrieval timestamps are separate fields.

## Why NASA POWER cannot provide future forecasts

NASA POWER serves historical and near-real-time reanalysis/assimilation
products. It does not publish future weather forecasts through this endpoint.
For P02 fire-spread analysis, P04 UAV feasibility and P06 mission adaptation,
historical NASA POWER values can support validation, context and simulation,
but they must not be substituted for future wind forecasts or live mission
telemetry.

## Consumption examples

The service is independent from product calculations. Consumers should decide
how to use the data and state the limitations.

### P01 — FireFingerprint

```python
series = await weather_service.get_hourly_weather(lat, lon, start, end)
# Use historical humidity/wind/precipitation only as supplementary context.
```

### P02 — FireFuture

```python
historical = await weather_service.get_hourly_weather(lat, lon, start, end)
# Use for analysis/validation only.
# Do NOT use historical NASA POWER wind as a future wind forecast.
```

### P04 — Drone Guardian

```python
historical = await weather_service.get_hourly_weather(lat, lon, start, end)
# Use for environmental analysis and testing only.
# Historical wind cannot establish mission-time conditions or certify UAV safety.
```

### P06 — Mission Autopilot

```python
historical = await weather_service.get_hourly_weather(lat, lon, start, end)
# Use for simulation/testing only.
# Do NOT use historical observations as live mission telemetry.
```
