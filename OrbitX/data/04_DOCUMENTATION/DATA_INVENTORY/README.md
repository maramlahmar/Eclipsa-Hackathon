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

## ECMWF ERA5 hourly weather grid

| Item | Value |
| --- | --- |
| Source | ECMWF ERA5 reanalysis (Copernicus Climate Change Service) |
| Product | ERA5 single-level hourly data |
| Variables | `t2m`, `u10`, `v10`, `tp` |
| Coverage | Algeria subset, 18.75°N–37.25°N, 8.75°W–11.75°E |
| Grid | Regular latitude/longitude, 0.25°, 75 × 84 = 6,300 points |
| Period | 2025-08-01 00:00 to 2025-08-31 23:00 UTC |
| Timesteps | 744 hourly fields |
| Rows | 4,687,200 (744 × 6,300) |
| Temporal nature | Historical reanalysis, not a forecast |
| Raw storage | `data/01_RAW_DATA/04_WEATHER/ERA5/2025-08/` |
| Processed storage | `data/02_PROCESSED_DATA/WEATHER/ERA5/2025-08/` |
| Processed format | Deterministic gzip CSV plus JSON metadata |
| Ingestion code | `intelligence/era5/` |
| Ingestion script | `scripts/ingest_era5_grib.py` |
| Documentation | `data/04_DOCUMENTATION/DATA_SOURCES/ERA5.md` |

Notes:

- The raw GRIB archive is large and is not committed to Git.
- Processed outputs are committed so the team can use them directly.
- `tp` is the precipitation accumulated over the hour ending at the timestamp;
  `t2m`, `u10` and `v10` are instantaneous values for that hour.
- A grid cell is an area average, not a weather-station measurement.

### ERA5 file naming

```
data/01_RAW_DATA/04_WEATHER/ERA5/<period>/era5_algeria_<period>.grib
data/02_PROCESSED_DATA/WEATHER/ERA5/<period>/era5_hourly_grid_<period>_normalized.csv.gz
data/02_PROCESSED_DATA/WEATHER/ERA5/<period>/era5_hourly_grid_<period>_metadata.json
```

## NASA FIRMS active fire detections

| Item | Value |
| --- | --- |
| Source | NASA FIRMS (Fire Information for Resource Management System) |
| Service | Archive area download |
| Products | MODIS C6.1; VIIRS C2 (NOAA-20, NOAA-21, Suomi NPP) |
| Coverage | Algeria subset, roughly 19.5°N–37.1°N, 8.2°W–11.0°E |
| Period | 2018-01-01 to 2025-12-31 (NOAA-21 from 2023-03-01) |
| Detections | 1,774,452 across the four products |
| Retrieval date | 2026-12-04 |
| Raw storage | `data/01_RAW_DATA/01_NASA_FIRMS/<product>/` |
| Processed storage | `data/02_PROCESSED_DATA/SATELLITE/NASA_FIRMS/<product>/` |
| Processed format | Deterministic gzip CSV plus JSON metadata |
| Ingestion code | `intelligence/fire/` |
| Ingestion script | `scripts/ingest_nasa_firms.py` |
| Module | P01 FireFingerprint |
| Documentation | `data/01_RAW_DATA/01_NASA_FIRMS/README.md` |

Notes:

- Raw CSVs keep the exact FIRMS filenames and field values.
- MODIS `confidence` is numeric (0–100); VIIRS `confidence` is `l` / `n` / `h`.
  Normalise downstream rather than comparing raw values.
- A thermal detection is not a confirmed wildfire; P01 must cluster, check
  temporal persistence and evaluate competing hypotheses.
