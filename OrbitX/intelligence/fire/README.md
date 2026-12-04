# NASA FIRMS fire-detection integration

Python pipeline that validates the raw NASA FIRMS MODIS/VIIRS archive CSVs and
writes normalised detections with provenance metadata. It is the fire-side
counterpart of `intelligence/weather/`.

The package does **not** cluster detections, score hypotheses or confirm a
wildfire. Those are P01 FireFingerprint responsibilities.

## Layout

```
intelligence/fire/
├── __init__.py
├── exceptions.py   # typed integration errors
├── settings.py     # products, columns, confidence rules, paths
├── schemas.py      # pydantic metadata/provenance models
├── loader.py       # read + validate + normalise a raw CSV
├── storage.py      # deterministic gzip CSV + JSON metadata
├── service.py      # orchestration (one product or all)
└── tests/          # pytest suite with synthetic CSVs
```

## Usage

From the repository root:

```bash
# all products that have a raw CSV
python scripts/ingest_nasa_firms.py --all

# one product
python scripts/ingest_nasa_firms.py --product MODIS

# recompute even if the output is already current
python scripts/ingest_nasa_firms.py --product VIIRS_SNPP --force

# quick check on the first 1000 rows
python scripts/ingest_nasa_firms.py --product MODIS --limit 1000
```

Or from Python:

```python
from intelligence.fire import FirmsIngestionService

service = FirmsIngestionService()
result = service.ingest_product("MODIS")
print(result.rows_written, result.processed_path)
```

## Products and folders

| Product | Raw folder | Confidence scale |
| --- | --- | --- |
| `MODIS` | `data/01_RAW_DATA/01_NASA_FIRMS/MODIS/` | 0–100 |
| `VIIRS_NOAA20` | `data/01_RAW_DATA/01_NASA_FIRMS/VIIRS_NOAA20/` | `l` / `n` / `h` |
| `VIIRS_NOAA21` | `data/01_RAW_DATA/01_NASA_FIRMS/VIIRS_NOAA21/` | `l` / `n` / `h` |
| `VIIRS_SNPP` | `data/01_RAW_DATA/01_NASA_FIRMS/VIIRS_SNPP/` | `l` / `n` / `h` |

Each product folder must contain exactly one `.csv` archive file, or an
explicit path must be passed with `--input`.

## Validation rules

- Required FIRMS columns must all be present.
- Latitude must be in -90..90 and longitude in -180..180.
- `acq_date` must be `YYYY-MM-DD` and `acq_time` must be 1–4 digits.
- Invalid rows are rejected and counted by reason; they are never silently
  repaired.
- Exact duplicates and duplicate detection IDs are removed.
- Optional numeric fields (`brightness`, `bright_t31`, `frp`, `scan`, `track`)
  become null when unparseable. They are never replaced with zero.
- Output is sorted by acquisition time, latitude, longitude and detection ID so
  identical input produces identical output.

## Output

For each product:

```
data/02_PROCESSED_DATA/SATELLITE/NASA_FIRMS/<PRODUCT>/
├── nasa_firms_<product>_normalized.csv.gz
└── nasa_firms_<product>_metadata.json
```

- The gzip archive is written with `mtime=0` and no embedded filename, so the
  compressed bytes are deterministic for identical input.
- The metadata JSON records raw path/SHA-256/size, processed path/SHA-256/size,
  row counts, rejected reasons, date range, bounding box, confidence/day-night/
  fire-type distributions and the full column dictionary.
- Outputs marked `is_partial` (from `--limit`) are never treated as current, so
  a later full run always recomputes them.
- Unchanged raw input is skipped on the next run unless `--force` is used.

## Important limitations

- FIRMS detections are thermal anomalies, not confirmed wildfires.
- The archive is historical; it is not a live feed or a fire perimeter.
- VIIRS confidence `l/n/h` is ordinal. The stored score 30/60/90 is only for
  sorting and is not a probability.
- MODIS and VIIRS have different pixel sizes and confidence encodings; compare
  them carefully downstream.
- No clustering, temporal persistence analysis or hypothesis scoring is done
  here.

## Tests

```bash
python -m pytest intelligence/fire/tests -q
```

See `data/04_DOCUMENTATION/DATA_SOURCES/NASA_FIRMS.md` and
`data/04_DOCUMENTATION/DATA_DICTIONARY/NASA_FIRMS_DETECTIONS.md`.
