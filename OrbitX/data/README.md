# VIGIFEU DZ data directory

This tree keeps raw and processed data separate. Raw source files are
immutable; normalised or derived outputs live under `02_PROCESSED_DATA/`.

```
data/
├── 01_RAW_DATA/
│   ├── 01_NASA_FIRMS/        # MODIS, VIIRS_NOAA20, VIIRS_NOAA21, VIIRS_SNPP
│   └── 04_WEATHER/
│       ├── ERA5/             # raw GRIB archives (not committed)
│       │   └── 2025-08/
│       └── NASA_POWER/
│           └── HOURLY/
├── 02_PROCESSED_DATA/
│   ├── SATELLITE/            # normalised fire detections
│   └── WEATHER/
│       ├── ERA5/             # normalised hourly weather grids
│       │   └── 2025-08/
│       └── HISTORICAL/       # normalised NASA POWER series
├── 03_MODULE_DATA/           # P01–P06 module outputs
└── 04_DOCUMENTATION/
    ├── DATA_SOURCES/
    ├── DATA_DICTIONARY/
    └── DATA_INVENTORY/
```

See `04_DOCUMENTATION/` for source notes, fields and the dataset inventory.
The point weather integration code lives in `intelligence/weather/`; the ERA5
gridded weather pipeline lives in `intelligence/era5/`; the FIRMS ingestion
pipeline lives in `intelligence/fire/` and feeds P01 in
`backend/earth_intelligence/`.
