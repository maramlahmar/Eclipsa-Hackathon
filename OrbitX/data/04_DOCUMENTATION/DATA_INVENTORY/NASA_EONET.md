# NASA EONET data inventory

## Storage roots

| Content | Location | Mutability |
| --- | --- | --- |
| Organizer historical dataset | `data/01_RAW_DATA/02_NASA_EONET/HISTORICAL/` | Immutable; never overwrite. |
| Dynamic API response bodies | `data/01_RAW_DATA/02_NASA_EONET/DYNAMIC/` | Append-only timestamped snapshots. |
| Retrieval metadata | `data/01_RAW_DATA/02_NASA_EONET/RETRIEVAL_METADATA/` | Append-only timestamped records. |
| Normalized event snapshots | `data/02_PROCESSED_DATA/GEOSPATIAL/EONET/` | Append-only timestamped snapshots. |
| Sync state | `data/02_PROCESSED_DATA/GEOSPATIAL/EONET/sync_state.json` | Latest mutable pointer. |

## Historical organizer dataset

`data/01_RAW_DATA/02_NASA_EONET/HISTORICAL/eonet_curated_events_5000.json`

- 1,222,112 bytes.
- SHA-256 `3e84a33d5e23b2fe62206c4e0838152377e66fa6d72a6bb7dcc79f972f5eec91`.
- Audited as structurally EONET-like but synthetic, not an authentic NASA
  export. See
  `data/04_DOCUMENTATION/DATA_SOURCES/NASA_EONET_DATASET_AUDIT.md`.
- Never moved, renamed, modified or overwritten by the integration.

## Naming conventions

Dynamic raw snapshots:

```text
eonet_<resource>_<short-query-label>_retrieved_<UTC timestamp>_<short hash>.json
```

Examples:

- `eonet_events_category-wildfires_status-open_retrieved_...json`
- `eonet_events_category-wildfires_status-all_bbox_retrieved_...json`
- `eonet_categories_catalog_retrieved_...json`

Retrieval metadata:

```text
eonet_<resource>_metadata_<short-query-label>_retrieved_<UTC timestamp>_<short hash>.json
```

Normalized event snapshots:

```text
eonet_events_normalized_<short-query-label>_retrieved_<UTC timestamp>_<short hash>.json
```

The UTC timestamp includes microseconds. Files are created exclusively; an
existing filename is never overwritten. The metadata file is the authoritative
record of the exact endpoint and query parameters because the filename uses a
short label.

## Live snapshots created by the 2026-12-04 integration runs

Two live runs were preserved. The latest run used the compact filename labels
and included original event IDs in retrieval metadata.

Run command:

```bash
python scripts/fetch_nasa_eonet.py --start 2026-11-01 --end 2026-12-04 --limit 100
```

Latest dynamic raw responses:

- `data/01_RAW_DATA/02_NASA_EONET/DYNAMIC/eonet_categories_catalog_retrieved_20261204T045522621220Z_a3e9c492a313.json`
- `data/01_RAW_DATA/02_NASA_EONET/DYNAMIC/eonet_events_category-wildfires_status-open_retrieved_20261204T045527879685Z_36457a037cd2.json`
- `data/01_RAW_DATA/02_NASA_EONET/DYNAMIC/eonet_events_category-wildfires_status-all_bbox_retrieved_20261204T045529695339Z_4317a4e9a40a.json`
- `data/01_RAW_DATA/02_NASA_EONET/DYNAMIC/eonet_events_category-wildfires_status-all_start-20261101_end-20261204_retrieved_20261204T045532019713Z_09c9b3482ac7.json`

Latest retrieval metadata:

- `data/01_RAW_DATA/02_NASA_EONET/RETRIEVAL_METADATA/eonet_categories_metadata_catalog_retrieved_20261204T045522621220Z_ec465f137bc0.json`
- `data/01_RAW_DATA/02_NASA_EONET/RETRIEVAL_METADATA/eonet_events_metadata_category-wildfires_status-open_retrieved_20261204T045527879685Z_5a92858aa059.json`
- `data/01_RAW_DATA/02_NASA_EONET/RETRIEVAL_METADATA/eonet_events_metadata_category-wildfires_status-all_bbox_retrieved_20261204T045529695339Z_6a403f33de9c.json`
- `data/01_RAW_DATA/02_NASA_EONET/RETRIEVAL_METADATA/eonet_events_metadata_category-wildfires_status-all_start-20261101_end-20261204_retrieved_20261204T045532019713Z_dc363ccf0305.json`

Latest normalized snapshots:

- `data/02_PROCESSED_DATA/GEOSPATIAL/EONET/eonet_events_normalized_category-wildfires_status-open_retrieved_20261204T045527879685Z_de94498511aa.json`
- `data/02_PROCESSED_DATA/GEOSPATIAL/EONET/eonet_events_normalized_category-wildfires_status-all_bbox_retrieved_20261204T045529695339Z_11f64a79ef64.json`
- `data/02_PROCESSED_DATA/GEOSPATIAL/EONET/eonet_events_normalized_category-wildfires_status-all_start-20261101_end-20261204_retrieved_20261204T045532019713Z_e03bfc187396.json`

Sync state:

- `data/02_PROCESSED_DATA/GEOSPATIAL/EONET/sync_state.json`

The earlier run (`..._20261204T0448...`) remains preserved as required; it was
not overwritten or deleted. The metadata file is authoritative for exact query
parameters and original event IDs.

## Live snapshot counts

| Snapshot | API events | Normalized events | Notes |
| --- | ---: | ---: | --- |
| Open wildfires | 100 | 100 | Live run used `limit=100`; 7,195 were available. |
| Algeria bbox wildfires | 26 | 26 | Local bbox check removed 0; 5 of 26 were titled Spain/Tunisia. |
| Historical wildfires 2026-11-01 to 2026-12-04 | 100 | 100 | Live run used `limit=100`; 698 were available. |

## Retention and immutability

- Raw API bodies are never rewritten.
- Normalized snapshots are never rewritten.
- Retrieval metadata records are never rewritten.
- `sync_state.json` is updated atomically and is the only mutable file.
- Historical snapshots remain traceable through `sync_state.json` and each
  normalized event's `original_event_reference`.
