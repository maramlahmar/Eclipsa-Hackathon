# Data inventory

## NASA POWER hourly weather

| Item | Value |
| --- | --- |
| Source | NASA POWER (Prediction Of Worldwide Energy Resources) |
| Service | Hourly point API |
| Endpoint | `https://power.larc.nasa.gov/api/temporal/hourly/point` |
| Variables | `T2M`, `RH2M`, `WS10M`, `WD10M`, `PRECTOTCORR` |
| Community | `RE` |
| Time standard | UTC |
| Hourly availability | 2001-01-01 to near real time |
| Processing delay | 2–3 days for meteorological parameters |
| API key | Not required for standard public requests |
| Raw storage | `data/01_RAW_DATA/04_WEATHER/NASA_POWER/HOURLY/` |
| Processed storage | `data/02_PROCESSED_DATA/WEATHER/HISTORICAL/` |
| Retrieval code | `intelligence/weather/` |
| Integration script | `scripts/fetch_nasa_power_weather.py` |

## Raw file naming

```
nasa_power_hourly_lat<lat><N|S>_lon<lon><E|W>_<start>_<end>_retrieved_<timestamp>_<hash>.json
```

Example:

```
nasa_power_hourly_lat36.720566N_lon3.029026E_20240101_20240102_retrieved_20240105T120000Z_ab12cd34ef56.json
```

## Processed file naming

```
nasa_power_hourly_normalized_lat<lat><N|S>_lon<lon><E|W>_<start>_<end>_retrieved_<timestamp>_<hash>.json
```

## Governance

- Raw files are immutable and are never overwritten.
- Identical raw responses are de-duplicated with a stable SHA-256 fingerprint
  that ignores volatile API processing-time metadata.
- Normalised files reference the raw file by path and hash.
- Source, retrieval timestamp, coordinates, requested period, units, API
  parameters, API version, fill value and underlying data sources are recorded.
- Observation timestamps and retrieval timestamps remain separate.
- NASA POWER historical data is not a future forecast and must not be used as
  live mission telemetry.
