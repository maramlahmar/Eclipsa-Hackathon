# Processed satellite data

Normalised, validated fire detections derived from the raw NASA FIRMS archive
CSVs. No clustering or incident classification is done at this layer.

```
NASA_FIRMS/
├── MODIS/
├── VIIRS_NOAA20/
├── VIIRS_NOAA21/
└── VIIRS_SNPP/
```

Each product folder contains:

- `nasa_firms_<product>_normalized.csv.gz` — deterministic gzip CSV with the
  columns documented in
  `data/04_DOCUMENTATION/DATA_DICTIONARY/NASA_FIRMS_DETECTIONS.md`.
- `nasa_firms_<product>_metadata.json` — raw/processed SHA-256, row counts,
  rejection reasons, date range, bounding box, distributions and notes.

Regenerate with:

```bash
python scripts/ingest_nasa_firms.py --all
```

Rules:

- Outputs are derived data; the raw CSVs remain the source of truth.
- Missing optional values are null, never zero.
- A detection is a thermal anomaly, not a confirmed wildfire.
- Module-level clustering, persistence and hypothesis outputs belong in
  `data/03_MODULE_DATA/P01_FIREFINGERPRINT/`.
