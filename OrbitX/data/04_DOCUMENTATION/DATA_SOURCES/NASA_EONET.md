# NASA EONET v3 data source

## Source

**NASA EONET (Earth Observatory Natural Event Tracker)**  
Official documentation: <https://eonet.gsfc.nasa.gov/docs/v3>  
API base: `https://eonet.gsfc.nasa.gov/api/v3`

**No API key is required** for the public v3 API.

EONET is a curated natural-event catalogue. It is not a thermal-detection feed,
not a fire-perimeter product, and not a replacement for NASA FIRMS. An event with
`status = open` means the catalogue entry has not been closed; it does not prove
that a fire is actively burning at the time of retrieval.

## Endpoints used

| Purpose | Method and path |
| --- | --- |
| Event search | `GET /events` |
| Category catalogue | `GET /categories` |

### `GET /events` parameters supported by the connector

| Parameter | Meaning |
| --- | --- |
| `category` | Category ID, for example `wildfires`. |
| `status` | `open`, `closed`, or `all`. |
| `days` | Restrict to the last N days. |
| `start` | Start date, `YYYY-MM-DD`. |
| `end` | End date, `YYYY-MM-DD`; must be on or after `start`. |
| `limit` | Maximum number of events requested. |
| `bbox` | Bounding box in EONET order: `min_lon,max_lat,max_lon,min_lat`. |
| `source` | Optional source filter supported by the API. |

The connector validates parameter types and ranges before making a request. It
preserves the exact API response body and all returned event fields.

## Algeria bounding box

Initial filter:

- `min_lon = -8.7`
- `min_lat = 18.9`
- `max_lon = 12.0`
- `max_lat = 37.1`

In EONET bbox order: `-8.7,37.1,12,18.9`.

The API bbox filter is followed by a local geometry check. **This is not exact
national-boundary filtering.** No verified Algerian national boundary dataset is
currently present in the project. A future exact filter should use an
authoritative boundary layer and a proper spatial predicate.

Live test observation (2026-12-04, `status=all`, `limit=100`):

- API returned **26** wildfire events for the bbox.
- Local geometry filter retained **26** and removed **0**.
- **21** titles mentioned Algeria.
- **5** bbox matches were outside Algeria by title: two Spain events and three
  Tunisia events.
- All 26 bbox matches were `closed` at retrieval time.

This illustrates why a bbox match must not be described as an exact Algeria
intersection.

## Live integration results

Run date: **2026-12-04 UTC**. The live script was run with `--limit 100` because
the open-wildfire collection was large.

| Check | Result |
| --- | --- |
| `GET /categories` | 13 categories returned. |
| `GET /events?category=wildfires&status=open` | 7,195 events available; 100 retrieved/stored by the limited live run. |
| Algeria bbox, `category=wildfires`, `status=all` | 26 events returned; 26 retained by local bbox geometry check. |
| Historical `2026-11-01` to `2026-12-04`, `category=wildfires`, `status=all` | 698 events available; 100 retrieved/stored by the limited live run. |
| Raw/normalized/metadata/sync files | All verified present. |

The exact live counts change as EONET is updated. The counts above are a
timestamped observation, not a permanent catalogue size.

## Categories observed on 2026-12-04

`drought`, `dustHaze`, `earthquakes`, `floods`, `landslides`, `manmade`,
`seaLakeIce`, `severeStorms`, `snow`, `tempExtremes`, `volcanoes`, `waterColor`,
`wildfires`.

The connector does not hard-code this list for retrieval decisions. Callers
should use `GET /categories` to verify the current catalogue.

## Storage

- Historical organizer file:
  `data/01_RAW_DATA/02_NASA_EONET/HISTORICAL/eonet_curated_events_5000.json`
  (immutable; audited as synthetic and not authentic NASA data).
- Dynamic raw responses:
  `data/01_RAW_DATA/02_NASA_EONET/DYNAMIC/`
- Retrieval metadata:
  `data/01_RAW_DATA/02_NASA_EONET/RETRIEVAL_METADATA/`
- Normalized events:
  `data/02_PROCESSED_DATA/GEOSPATIAL/EONET/`
- Sync state:
  `data/02_PROCESSED_DATA/GEOSPATIAL/EONET/sync_state.json`

Raw files preserve the exact response body. Metadata records the endpoint,
query parameters, retrieval timestamp, status code, response counts, original
event IDs, duplicate IDs and file references. Normalized files reference the raw
snapshot by path and SHA-256.

## Update behavior and latency

- EONET is a curated catalogue, so event status and geometry can lag the
  underlying source.
- Do not poll aggressively. The integration exposes a configurable retrieval
  interval (default 3600 seconds) but does not start a background loop.
- Preserve every retrieval snapshot; the sync state is the only mutable
  processed file.
- Event IDs are the synchronization key. Do not treat an event's latest
  geometry observation as a live fire location.

## Attribution

Source: NASA EONET, NASA Earth Science Data and Information System. See the
official EONET documentation for current attribution and usage guidance:
<https://eonet.gsfc.nasa.gov/>.
