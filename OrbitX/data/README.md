# VIGIFEU DZ data directory

This tree keeps raw and processed data separate. Raw source files are
immutable; normalised or derived outputs live under `02_PROCESSED_DATA/`.

```
data/
├── 01_RAW_DATA/
│   └── 04_WEATHER/
│       └── NASA_POWER/
│           └── HOURLY/
├── 02_PROCESSED_DATA/
│   └── WEATHER/
│       └── HISTORICAL/
└── 04_DOCUMENTATION/
    ├── DATA_SOURCES/
    ├── DATA_DICTIONARY/
    └── DATA_INVENTORY/
```

See `04_DOCUMENTATION/` for the NASA POWER source notes, fields and inventory.
The weather integration code lives in `intelligence/weather/`.
