# Scripts

## NASA FIRMS fire detections

`ingest_nasa_firms.py` validates the raw FIRMS archive CSVs, removes invalid and
duplicate rows, normalises confidence and timestamps, and writes gzip CSV
outputs plus JSON metadata.

```bash
python scripts/ingest_nasa_firms.py --all
python scripts/ingest_nasa_firms.py --product MODIS
```

Code: `intelligence/fire/`. See `data/04_DOCUMENTATION/DATA_SOURCES/NASA_FIRMS.md`.

## ECMWF ERA5 weather grids

`ingest_era5_grib.py` validates raw ERA5 GRIB files, converts temperature to
Celsius, derives wind speed/direction and converts precipitation to
millimetres. It writes deterministic gzip CSV outputs plus JSON metadata.

```bash
python scripts/ingest_era5_grib.py --all
python scripts/ingest_era5_grib.py --period 2025-08
python scripts/ingest_era5_grib.py --input data/01_RAW_DATA/04_WEATHER/ERA5/2025-08/era5_algeria_2025-08.grib
```

Requires the optional `xarray`, `cfgrib` and `eccodes` packages.

Code: `intelligence/era5/`. See `data/04_DOCUMENTATION/DATA_SOURCES/ERA5.md`.

## NASA POWER weather

`fetch_nasa_power_weather.py` retrieves historical hourly weather from the NASA
POWER point API and stores both the raw response and a normalised series.

```bash
python scripts/fetch_nasa_power_weather.py --start 2024-01-01 --end 2024-01-02
```

Code: `intelligence/weather/`. See `data/04_DOCUMENTATION/DATA_SOURCES/NASA_POWER.md`.

