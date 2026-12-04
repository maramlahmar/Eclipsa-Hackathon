# NASA EONET raw data

## `HISTORICAL/`

Contains the organizer-provided file:

```text
eonet_curated_events_5000.json
```

This file is **immutable**. It was audited and found to be structurally
EONET-like but synthetic, not an authentic NASA export. See
`data/04_DOCUMENTATION/DATA_SOURCES/NASA_EONET_DATASET_AUDIT.md`.

Do not move, rename, modify or overwrite it. The EONET integration only reads
the historical tree when explicitly asked to audit the organizer file.

## `DYNAMIC/`

Contains exact response bodies from the live NASA EONET v3 API. Each file is a
timestamped snapshot and is never overwritten.

## `RETRIEVAL_METADATA/`

Contains one metadata record per dynamic response, including:

- API endpoint and exact query parameters;
- retrieval timestamp;
- HTTP status;
- number of events returned by the API;
- original event IDs returned by the API;
- unique, locally retained and locally filtered event counts;
- duplicate event IDs;
- raw and normalized file references with SHA-256 hashes;
- Algeria bbox details and the national-boundary limitation.

## Related documentation

- `intelligence/eonet/README.md`
- `data/04_DOCUMENTATION/DATA_SOURCES/NASA_EONET.md`
- `data/04_DOCUMENTATION/DATA_DICTIONARY/NASA_EONET_EVENTS.md`
- `data/04_DOCUMENTATION/DATA_INVENTORY/NASA_EONET.md`
