# NASA EONET integration implementation report

**Date:** 2026-12-04  
**Scope:** audit the organizer EONET dataset and implement a reusable, tested
NASA EONET v3 connector for VIGIFEU DZ.

## Status

- Organizer dataset audited and preserved unchanged.
- Reusable EONET v3 connector, normalization, storage and synchronization
  implemented under `intelligence/eonet/`.
- Automated mocked test suite implemented and passing.
- Live API checks completed for categories, open wildfires, Algeria bbox,
  historical retrieval and storage.
- Exact Algerian national-boundary filtering is **not implemented** because no
  verified boundary dataset is available in the project.

## Files

### Implementation

- `intelligence/eonet/api_connector.py`
- `intelligence/eonet/exceptions.py`
- `intelligence/eonet/geometry.py`
- `intelligence/eonet/normalizer.py`
- `intelligence/eonet/schemas.py`
- `intelligence/eonet/service.py`
- `intelligence/eonet/settings.py`
- `intelligence/eonet/storage.py`
- `intelligence/eonet/sync.py`
- `intelligence/eonet/__init__.py`
- `intelligence/eonet/README.md`
- `backend/earth_intelligence/providers/eonet.py` (thin compatibility shim to
  the reusable package)
- `backend/.env.example` (EONET configuration variables)

### Scripts

- `scripts/fetch_nasa_eonet.py` — live integration script.
- `scripts/audit_eonet_dataset.py` — read-only organizer dataset audit.

### Tests

- `intelligence/eonet/tests/test_api_connector.py`
- `intelligence/eonet/tests/test_eonet_service.py`
- `intelligence/eonet/tests/test_geometry.py`
- `intelligence/eonet/tests/conftest.py`

### Documentation

- `data/04_DOCUMENTATION/DATA_SOURCES/NASA_EONET_DATASET_AUDIT.md`
- `data/04_DOCUMENTATION/DATA_SOURCES/NASA_EONET.md`
- `data/04_DOCUMENTATION/DATA_DICTIONARY/NASA_EONET_EVENTS.md`
- `data/04_DOCUMENTATION/DATA_INVENTORY/NASA_EONET.md`
- `data/01_RAW_DATA/02_NASA_EONET/README.md`

## API support

Base URL: `https://eonet.gsfc.nasa.gov/api/v3`

| Endpoint | Support |
| --- | --- |
| `GET /events` | `category`, `status=open/closed/all`, `days`, `start`, `end`, `limit`, `bbox`, `source` |
| `GET /categories` | Current category catalogue |

No API key is required.

EONET bbox order is `min_lon,max_lat,max_lon,min_lat`. The Algeria bbox is
`-8.7,37.1,12,18.9`.

## Storage

| Content | Location |
| --- | --- |
| Organizer historical dataset | `data/01_RAW_DATA/02_NASA_EONET/HISTORICAL/eonet_curated_events_5000.json` |
| Dynamic raw API responses | `data/01_RAW_DATA/02_NASA_EONET/DYNAMIC/` |
| Retrieval metadata | `data/01_RAW_DATA/02_NASA_EONET/RETRIEVAL_METADATA/` |
| Normalized events | `data/02_PROCESSED_DATA/GEOSPATIAL/EONET/` |
| Sync state | `data/02_PROCESSED_DATA/GEOSPATIAL/EONET/sync_state.json` |

Raw and normalized snapshots use timestamped, exclusive filenames and are never
overwritten. Retrieval metadata records the endpoint, exact query parameters,
retrieval time, HTTP status, returned counts, original event IDs, duplicate IDs,
bbox, boundary note and raw/normalized file references.

## Organizer dataset audit

- File size: 1,222,112 bytes.
- SHA-256: `3e84a33d5e23b2fe62206c4e0838152377e66fa6d72a6bb7dcc79f972f5eec91`.
- Valid JSON; 5,000 events.
- Event IDs `EONET_10000` through `EONET_14999`, sequential, no duplicates.
- Fields per event: only `id`, `title`, `categories`, `geometry`.
- Categories: wildfires 1,288; floods 1,275; severeStorms 1,225; dustHaze 1,212.
- Geometry: 3,789 Points, 1,211 Polygons; one observation per event.
- All 1,211 polygons are closed five-position axis-aligned rectangles.
- Observation dates: 2026-11-27 to 2026-12-01 only.
- Algeria bbox: 3,381 inside, 1,619 outside, 0 without geometry; 861 wildfires
  inside the bbox.
- No invalid coordinates, no duplicate IDs, no missing required fields.
- Missing official optional fields everywhere: `description`, `link`, `closed`,
  `sources`, and geometry magnitude fields.

**Conclusion:** the organizer file is structurally EONET-like but synthetic, not
an authentic NASA export. It is preserved unchanged and documented as a
synthetic parser/normalization fixture. It must not be used as authoritative
wildfire data.

## Test results

```text
python -m pytest -q
55 passed
```

This includes 30 EONET tests plus the pre-existing 25 weather tests. The EONET
tests use mocked HTTP responses only and cover:

- success and empty responses;
- invalid JSON, HTTP errors, timeout and connection errors;
- missing optional fields;
- multiple geometry observations;
- Point and Polygon geometry;
- invalid coordinates;
- duplicate event IDs;
- new, updated and unchanged event detection;
- historical snapshot preservation;
- Algeria local bbox filtering;
- category retrieval;
- retrieval interval helpers.

## Live integration results

Run command:

```bash
python scripts/fetch_nasa_eonet.py --start 2026-11-01 --end 2026-12-04 --limit 100
```

| Check | Live result |
| --- | --- |
| `GET /categories` | 13 categories returned. |
| Open wildfires | 100 retrieved/stored by the limited run; the full API response contained 7,195 events. |
| Algeria bbox wildfires | 26 returned by API; 26 retained by local bbox geometry check; 21 titles mentioned Algeria, 5 were Spain/Tunisia. |
| Historical wildfires, 2026-11-01 to 2026-12-04 | 100 retrieved/stored by the limited run; the full API response contained 698 events. |
| Storage verification | Raw, normalized, metadata and sync-state files all existed. |

No zero-result or missing-file result was hidden or replaced with fabricated
data.

## Limitations

- Exact Algeria national-boundary filtering is not implemented. Bbox membership
  is only an initial spatial filter and can include Spain, Tunisia, Morocco or
  offshore locations.
- EONET is not a thermal detection feed and is not a replacement for FIRMS.
- An open EONET event does not prove active burning at the retrieval time.
- EONET geometry is not necessarily a precise fire perimeter.
- EONET v3 does not provide an event-creation timestamp; `created_at` remains
  `null`. It is kept distinct from first/last geometry observation, closure and
  retrieval timestamps.
- The organizer dataset is synthetic and must not be used for operational
  event counts.

## Manual commands

```bash
# Mocked tests
python -m pytest intelligence/eonet/tests -q

# Live integration checks
python scripts/fetch_nasa_eonet.py --start 2026-11-01 --end 2026-12-04 --limit 100

# Read-only organizer dataset audit
python scripts/audit_eonet_dataset.py
python scripts/audit_eonet_dataset.py --json --output audit.json
```

## Integration boundaries

EONET is supplementary context for P01/P03. Do not automatically merge EONET
events with FIRMS incidents. Any future matching should use spatial proximity,
temporal overlap, geometry, status and source information, and must keep the
original provenance.
