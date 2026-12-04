# NASA EONET v3 integration

This package provides reusable access to the official **NASA EONET v3**
natural-event catalogue. It is intended as contextual information for
**P01 FireFingerprint** and **P03 Alert Brain**.

> **EONET is not NASA FIRMS.**
> EONET is a curated catalogue of natural events, not a thermal-detection feed.
> An event with `status = open` means the catalogue entry has not been closed; it
> does **not** prove that a fire is actively burning at the current moment.
> EONET geometry must not be treated as a precise fire perimeter unless the
> original source explicitly supports that interpretation.

> **Algeria filtering is bounding-box filtering only.**
> The initial box is `min_lon=-8.7, min_lat=18.9, max_lon=12.0, max_lat=37.1`.
> A box match is not proof of intersection with Algeria's exact national
> boundary. No verified national-boundary dataset is currently wired in. The
> live test demonstrated the limitation: 26 wildfire events matched the box, but
> 5 were titled Spain or Tunisia, not Algeria.

## API

No API key is required.

| Purpose | Endpoint |
| --- | --- |
| Events | `GET https://eonet.gsfc.nasa.gov/api/v3/events` |
| Categories | `GET https://eonet.gsfc.nasa.gov/api/v3/categories` |

Supported `/events` parameters:

| Parameter | Notes |
| --- | --- |
| `category` | For example `wildfires`. |
| `status` | `open`, `closed`, or `all`. |
| `days` | Positive integer. |
| `start`, `end` | ISO dates (`YYYY-MM-DD`); `end >= start`. |
| `limit` | Positive integer. |
| `bbox` | EONET order: `min_lon,max_lat,max_lon,min_lat`. |
| `source` | Optional source filter supported by the API. |

Use `GET /categories` to verify the current catalogue. The live API currently
returns 13 categories; do not assume that list is permanent.

## Module contents

| File | Responsibility |
| --- | --- |
| `api_connector.py` | Async `httpx` connector, request validation and domain errors. |
| `schemas.py` | Raw/normalized Pydantic models, metadata and sync models. |
| `normalizer.py` | Raw event to normalized internal event conversion. |
| `geometry.py` | Dependency-free Point/Polygon bbox checks and validation. |
| `service.py` | Retrieval, local bbox filtering, normalization, persistence and sync. |
| `storage.py` | Raw snapshots, metadata, normalized snapshots and sync state. |
| `sync.py` | Native-ID synchronization and change detection. |
| `settings.py` | Central configuration, environment overrides and limitation notes. |
| `exceptions.py` | Domain-specific connector, validation and storage errors. |

## Usage

### Open and closed wildfires

```python
import asyncio
from intelligence.eonet import EonetService

async def main():
    service = EonetService()

    open_result = await service.fetch_wildfires_open(limit=100)
    print(open_result.collection.event_count)
    print(open_result.raw_response_file.path)
    print(open_result.normalized_file.path)

    closed_result = await service.fetch_wildfires_closed(limit=100)
    print(closed_result.collection.event_count)

asyncio.run(main())
```

### Arbitrary filters and a date range

```python
from datetime import date

result = await service.fetch_events(
    category="wildfires",
    status="all",
    start=date(2026, 11, 1),
    end=date(2026, 12, 4),
    limit=100,
)
```

### Algeria bounding box

```python
from intelligence.eonet import ALGERIA_BBOX

result = await service.fetch_algeria_wildfires(status="all", limit=100)
print(result.collection.api_event_count)          # events returned by API
print(result.collection.local_event_count)        # retained after local geometry check
print(result.collection.local_filtered_out_count) # removed by local geometry check
print(result.collection.exact_national_boundary_supported)  # False
```

The connector also accepts a `BoundingBox` or a four-value EONET-order
sequence/string:

```python
from intelligence.eonet import BoundingBox

bbox = BoundingBox(min_lon=-8.7, min_lat=18.9, max_lon=12.0, max_lat=37.1)
result = await service.fetch_events(category="wildfires", bbox=bbox)
```

### Categories

```python
categories_result = await service.fetch_categories()
for category in categories_result.categories:
    print(category.id, category.title)
```

## Normalized representation

Each normalized event includes:

- `event_id`, `title`, `description`, `link`
- `categories` and `sources`, preserving unknown extra fields
- `status` (`open`, `closed`, or `unknown`)
- `created_at` (always `null`: EONET v3 does not supply event creation time)
- `first_observation_at`, `last_observation_at`, `closed_at`
- every geometry observation, with `date`, `type`, `coordinates`
- magnitude fields at observation level and the latest non-null value at event
  level (with `magnitude_observation_date`)
- `original_event_reference` containing the raw response path, event ID and a
  stable source-event hash
- `data_source` and `retrieval_timestamp`
- `additional_fields` for unknown raw event fields

Do not confuse:

| Timestamp | Meaning |
| --- | --- |
| `created_at` | Event creation time; not supplied by EONET v3, remains `null`. |
| `first_observation_at` | Earliest geometry observation date on the event. |
| `last_observation_at` | Latest geometry observation date on the event. |
| `closed_at` | Event closure timestamp returned by EONET, if any. |
| `retrieval_timestamp` | When this integration called the API. |

Missing optional fields become `null` or `[]`; source information is not
silently discarded. Invalid coordinates are preserved and flagged in
`is_valid_geometry`, `validation_errors` and `validation_warnings`; they never
match a bbox filter.

## Synchronization

- Events are identified by their native EONET ID.
- New, updated and unchanged events are reported separately.
- Duplicate IDs within one response are de-duplicated using the first
  occurrence; duplicates are reported in metadata and the sync summary.
- Raw and normalized snapshots are timestamped and never overwritten.
- `sync_state.json` records `first_seen_at`, `last_retrieved_at`,
  `last_changed_at`, status, source hash and the latest snapshot paths.
- Events absent from a later response remain in the sync state with their prior
  timestamps so their snapshots remain traceable.

The configured retrieval interval is available through
`EonetConfig.retrieval_interval_seconds` and the helpers
`EonetService.is_retrieval_due()` and `EonetService.next_retrieval_at()`.
**No background polling loop is started.**

## Storage

```text
data/
├── 01_RAW_DATA/
│   └── 02_NASA_EONET/
│       ├── HISTORICAL/
│       │   └── eonet_curated_events_5000.json   # organizer file, immutable
│       ├── DYNAMIC/
│       │   └── eonet_events_...json             # exact API response bodies
│       └── RETRIEVAL_METADATA/
│           └── eonet_events_metadata_...json    # endpoint, params, counts
└── 02_PROCESSED_DATA/
    └── GEOSPATIAL/
        └── EONET/
            ├── eonet_events_normalized_...json
            └── sync_state.json
```

The organizer dataset is never moved, renamed, modified or overwritten.

## Tests

Automated tests use mocked HTTP responses and never call the live API:

```bash
python -m pytest intelligence/eonet/tests -q
```

The suite covers successful responses, empty responses, invalid JSON, HTTP
errors, timeouts, missing optional fields, multiple observations, Point and
Polygon geometry, invalid coordinates, duplicate IDs, new/updated detection,
historical snapshot preservation and Algeria filtering.

## Live integration script

```bash
python scripts/fetch_nasa_eonet.py --start 2026-11-01 --end 2026-12-04 --limit 100
```

The script runs all five requested live checks and prints the raw, metadata,
normalized and sync-state paths. If the API returns zero events, it reports that
accurately; it never fabricates records.

## Audit the organizer dataset

```bash
python scripts/audit_eonet_dataset.py
python scripts/audit_eonet_dataset.py --json --output audit.json
```

The organizer file at
`data/01_RAW_DATA/02_NASA_EONET/HISTORICAL/eonet_curated_events_5000.json` was
found to be structurally EONET-like but **synthetic**, not an authentic NASA
export. See
`data/04_DOCUMENTATION/DATA_SOURCES/NASA_EONET_DATASET_AUDIT.md`.

## Configuration

| Variable | Default |
| --- | --- |
| `NASA_EONET_BASE_URL` | `https://eonet.gsfc.nasa.gov/api/v3` |
| `NASA_EONET_EVENTS_PATH` | `/events` |
| `NASA_EONET_CATEGORIES_PATH` | `/categories` |
| `NASA_EONET_TIMEOUT_SECONDS` | `60` |
| `NASA_EONET_CONNECT_TIMEOUT_SECONDS` | `10` |
| `NASA_EONET_RETRIEVAL_INTERVAL_SECONDS` | `3600` |
| `NASA_EONET_USER_AGENT` | `VIGIFEU-DZ-EONET/1.0 (...)` |
| `NASA_EONET_DATA_ROOT` | `<repository>/data` |

## Integration boundaries

- EONET can provide additional event context for P01 and P03.
- EONET is **not** a replacement for NASA FIRMS thermal detections.
- Do not automatically merge an EONET event with a FIRMS incident.
- Any future matching must consider spatial proximity, temporal overlap,
  geometry and source information.
- An EONET event can represent a regional wildfire rather than an individual
  thermal detection.
- EONET geometry is not a precise fire perimeter unless its source explicitly
  says so.
