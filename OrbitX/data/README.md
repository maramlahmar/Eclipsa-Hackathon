# VIGIFEU DZ data directory

This tree keeps raw and processed data separate. Raw source files are immutable; normalised or derived outputs live under `02_PROCESSED_DATA/`.

## Current structure (collected + organizer only)

```
data/
├── 01_RAW_DATA/
│   ├── 01_NASA_FIRMS/              # MODIS, VIIRS_NOAA20, VIIRS_NOAA21, VIIRS_SNPP
│   ├── 04_WEATHER/
│   │   ├── ERA5/                   # raw GRIB archives (gitignored)
│   │   └── NASA_POWER/HOURLY/      # raw NASA POWER point responses
│   ├── 06_GEOFABRIK/               # .geofabrik_download.json only; PBF not present locally
│   └── 08_ORGANIZER_DATA/
│       └── TRACK2_EARTHWATCH/      # immutable organizer challenge files
├── 02_PROCESSED_DATA/
│   ├── GEOSPATIAL/GEOFABRIK/       # Geofabrik sample GPKG (Algiers bbox, sample only)
│   ├── ORGANIZER/
│   │   └── TRACK2_EARTHWATCH/      # code-ready normalized organizer data
│   ├── SATELLITE/NASA_FIRMS/       # normalized fire detections
│   └── WEATHER/
│       ├── ERA5/                   # normalized hourly weather grids
│       └── HISTORICAL/             # normalized NASA POWER series
├── 03_MODULE_DATA/
│   ├── P01_FIREFINGERPRINT/
│   ├── P02_FIREFUTURE/
│   ├── P04_DRONE_GUARDIAN/
│   └── P05_SMARTSWEEP/
└── 04_DOCUMENTATION/
    ├── DATA_DICTIONARY/
    ├── DATA_INVENTORY/
    ├── DATA_QUALITY/
    ├── DATA_READINESS_HANDOFF.md   # START HERE for team
    └── DATA_SOURCES/
```

## Read first

- **Team handoff:** `04_DOCUMENTATION/DATA_READINESS_HANDOFF.md`
- **P01-P06 data map (which module uses which data):** `04_DOCUMENTATION/DATA_GUIDE_P01_P06.md`
- **Field contracts (all attributes):** `04_DOCUMENTATION/DATA_CONTRACTS.md`
- **Validation report:** `04_DOCUMENTATION/DATA_QUALITY/DATA_READINESS_REPORT.json`

## Rules

- **NASA data is NOT used.** Do not integrate NASA FIRMS, ERA5, or NASA POWER.
- Raw files are immutable; never overwrite them.
- Use processed normalized outputs for code.
- Organizer data is demo/simulation data - not live operational feeds.
- No additional external data collected beyond what is present here plus organizers.
- Geofabrik full extract not available; use the Algiers-bbox sample GPKG only.
