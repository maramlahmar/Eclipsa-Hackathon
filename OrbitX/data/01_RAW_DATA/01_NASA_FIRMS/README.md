# Raw NASA FIRMS fire detections

This directory preserves the original **NASA FIRMS active-fire archive**
downloads for Algeria. Each product lives in its own folder and keeps the exact
CSV filename issued by FIRMS.

## Files

| Folder | Satellite / product | File | Rows | Period |
| --- | --- | --- | ---: | --- |
| `MODIS/` | Terra + Aqua MODIS, Collection 6.1 | `fire_archive_M-C61_43562.csv` | 56,007 | 2018-01-01 to 2025-12-31 |
| `VIIRS_NOAA20/` | VIIRS on NOAA-20 (J1), Collection 2 | `fire_archive_J1V-C2_43563.csv` | 715,281 | 2018-04-01 to 2025-12-31 |
| `VIIRS_NOAA21/` | VIIRS on NOAA-21 (J2), Collection 2 | `fire_archive_J2V-C2_43564.csv` | 248,080 | 2023-03-01 to 2025-12-31 |
| `VIIRS_SNPP/` | VIIRS on Suomi NPP (S-NPP), Collection 2 | `fire_archive_SV-C2_43565.csv` | 755,084 | 2018-01-01 to 2025-12-31 |

Total: 1,774,452 detections. Retrieved 2026-12-04 from the NASA FIRMS archive
download interface (area subset covering Algeria, roughly 19.5°N–37.1°N and
8.2°W–11.0°E).

## Columns

| Column | Meaning |
| --- | --- |
| `latitude`, `longitude` | Detection location in decimal degrees (WGS 84) |
| `brightness` | Brightness temperature, Kelvin (MODIS band 21/22; VIIRS I-4) |
| `scan`, `track` | Pixel size at nadir, km |
| `acq_date`, `acq_time` | Acquisition date and UTC time (`HHMM`) |
| `satellite`, `instrument` | Platform and sensor |
| `confidence` | MODIS: 0–100; VIIRS: `l` / `n` / `h` (low / nominal / high) |
| `version` | FIRMS processing version |
| `bright_t31` | Brightness temperature at 31 µm, Kelvin |
| `frp` | Fire Radiative Power, MW |
| `daynight` | `D` = daytime, `N` = nighttime |
| `type` | 0 = presumed vegetation fire, 1 = active volcano, 2 = other static land source, 3 = offshore |

## Rules

- Files here are immutable. Do not edit, trim or overwrite them.
- Raw values stay exactly as received (including FIRMS confidence encodings).
- Do not treat a thermal detection as a confirmed wildfire; P01 handles
  clustering, persistence and competing hypotheses.
- Derived or normalised datasets belong in `data/02_PROCESSED_DATA/SATELLITE/`.
- Module-specific outputs belong in `data/03_MODULE_DATA/P01_FIREFINGERPRINT/`.
- Confidence is encoded differently for MODIS and VIIRS; normalise it downstream
  instead of comparing raw values.

## Source

NASA FIRMS (Fire Information for Resource Management System),
<https://firms.modaps.eosdis.nasa.gov/>. See
`data/04_DOCUMENTATION/DATA_INVENTORY/` for the catalog entry.

## Ingestion

Validate and normalise these files with:

```bash
python scripts/ingest_nasa_firms.py --all
```

The pipeline lives in `intelligence/fire/`. It writes gzip CSV detections and
JSON provenance metadata under
`data/02_PROCESSED_DATA/SATELLITE/NASA_FIRMS/<product>/`.
