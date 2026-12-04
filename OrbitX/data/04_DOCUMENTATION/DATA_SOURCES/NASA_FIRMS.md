# Data source: NASA FIRMS

## Provider

NASA FIRMS (Fire Information for Resource Management System), part of NASA's
Earth Science Data and Information System (ESDIS).

- Portal: https://firms.modaps.eosdis.nasa.gov/
- Archive downloads: https://firms.modaps.eosdis.nasa.gov/download/
- Active fire data: https://firms.modaps.eosdis.nasa.gov/active_fire/
- FAQ / confidence guidance: https://firms.modaps.eosdis.nasa.gov/faq/

## Products used

| Product | Sensor | Collection | Period in this project |
| --- | --- | --- | --- |
| `MODIS` | Terra + Aqua MODIS | 6.1 | 2018-01-01 to 2025-12-31 |
| `VIIRS_NOAA20` | VIIRS on NOAA-20 (J1) | 2 | 2018-04-01 to 2025-12-31 |
| `VIIRS_NOAA21` | VIIRS on NOAA-21 (J2) | 2 | 2023-03-01 to 2025-12-31 |
| `VIIRS_SNPP` | VIIRS on Suomi NPP (S-NPP) | 2 | 2018-01-01 to 2025-12-31 |

Coverage is an Algeria subset, roughly 19.5°N–37.1°N and 8.2°W–11.0°E. The four
raw files contain 1,774,452 detections in total.

## Archive format

Each download is a CSV with the standard FIRMS fields:

`latitude, longitude, brightness, scan, track, acq_date, acq_time, satellite,
instrument, confidence, version, bright_t31, frp, daynight, type`.

`acq_date` and `acq_time` are UTC. `acq_time` is `HHMM` (leading zeros may be
missing in some files). Missing optional numeric values are left empty by FIRMS;
the ingestion pipeline converts them to null, never zero.

## Confidence semantics

- **MODIS** `confidence` is a 0–100 value.
- **VIIRS** `confidence` is the ordinal class `l`, `n` or `h`.
- The two encodings are not directly comparable. The pipeline stores the raw
  value plus a scale tag; the numeric VIIRS score (30/60/90) is an ordinal
  mapping for sorting, not a calibrated probability.

## Temporal nature

FIRMS archive files are **historical satellite observations**. They are:

- not a live feed;
- not a confirmed fire perimeter;
- not a future spread forecast;
- not live UAV telemetry.

Archive latency depends on the product and on when the download was made. The
retrieval date for the current files is recorded in the dataset metadata.

## What this source is not

A FIRMS detection is a thermal anomaly. It can come from vegetation fire,
agricultural burning, an industrial heat source or an isolated sensor artefact.
P01 must cluster detections, check temporal persistence and evaluate competing
hypotheses before describing an incident as a potential wildfire.

## Ingestion

- Code: `intelligence/fire/`
- CLI: `scripts/ingest_nasa_firms.py`
- Raw storage: `data/01_RAW_DATA/01_NASA_FIRMS/<product>/`
- Processed storage: `data/02_PROCESSED_DATA/SATELLITE/NASA_FIRMS/<product>/`

## Attribution and terms

Consult NASA FIRMS for current terms, citation guidance and usage conditions:
https://firms.modaps.eosdis.nasa.gov/
