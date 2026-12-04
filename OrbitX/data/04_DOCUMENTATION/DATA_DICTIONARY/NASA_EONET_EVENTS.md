# NASA EONET normalized event data dictionary

This dictionary describes the normalized EONET event representation written
under `data/02_PROCESSED_DATA/GEOSPATIAL/EONET/`. The preserved raw response is
the source of truth and is referenced by each normalized event.

## Timestamps: do not confuse them

| Field | Meaning |
| --- | --- |
| `created_at` | Event creation time. EONET v3 does not supply it, so it remains `null`. |
| `first_observation_at` | Earliest geometry observation date on the event, as supplied in the geometry entries. |
| `last_observation_at` | Latest geometry observation date on the event. |
| `closed_at` | Event closure timestamp returned by EONET, if the event is closed. |
| `retrieval_timestamp` | When this integration called the API and stored the snapshot. |

A geometry observation date is not an API retrieval time. An event closure time
is not an observation time. An open event is not proof of active burning at the
current moment.

## Top-level normalized file

| Field | Type | Description |
| --- | --- | --- |
| `data_source` | string | Always `NASA EONET v3`. |
| `dataset_name` | string | `NASA EONET events`. |
| `endpoint` | string | API endpoint without query parameters. |
| `query_parameters` | object | Exact query parameters sent to the API. |
| `retrieval_timestamp` | ISO datetime | API retrieval time in UTC. |
| `event_count` | integer | Number of normalized events in this file (after local filtering, if any). |
| `api_event_count` | integer or null | Number of event objects returned by the API before local filtering. |
| `local_event_count` | integer or null | Number retained after the local bbox geometry check. |
| `local_filtered_out_count` | integer or null | Number removed by the local bbox geometry check. |
| `events` | array | Normalized event objects. |
| `duplicate_event_ids` | array of strings | Duplicate IDs detected in the API response; first occurrence was retained. |
| `bounding_box` | object or null | Bbox used for the request, including min/max values and EONET order. |
| `geometry_filter` | string | `none`, `custom_bbox`, or `algeria_bbox`. |
| `bbox_filter_note` | string or null | Explains that bbox filtering is not exact national-boundary filtering. |
| `exact_national_boundary_supported` | boolean | Currently `false`. |
| `national_boundary_note` | string or null | Boundary limitation note. |
| `usage_notes` | array of strings | Catalogue, open-status and geometry interpretation notes. |
| `raw_response_reference` | object or null | Path, SHA-256, size and storage time of the raw snapshot. |

## Normalized event fields

| Field | Type | Description |
| --- | --- | --- |
| `event_id` | string | Original EONET event ID. |
| `title` | string or null | Event title. |
| `description` | string or null | Event description if supplied. |
| `link` | string or null | Official EONET event link if supplied. |
| `categories` | array | Category objects; unknown category fields are preserved. |
| `status` | `open`, `closed`, `unknown` | Derived from the presence/value of `closed`. Missing `closed` becomes `unknown`, not `open`. |
| `created_at` | null | EONET v3 does not supply event creation time. |
| `first_observation_at` | string or null | Earliest geometry date, preserving the source timezone text. |
| `last_observation_at` | string or null | Latest geometry date, preserving the source timezone text. |
| `closed_at` | string or null | Raw closure timestamp, if any. |
| `geometry` | array | All geometry observations. |
| `sources` | array | Source objects; unknown source fields are preserved. |
| `magnitude_value` | number or null | Latest non-null magnitude value exposed at event level for convenience. |
| `magnitude_unit` | string or null | Unit associated with the event-level magnitude. |
| `magnitude_description` | string or null | Description associated with the event-level magnitude. |
| `magnitude_observation_date` | string or null | Geometry observation date that supplied the event-level magnitude. |
| `original_event_reference` | object | Traceability to the preserved raw event. |
| `data_source` | string | Always `NASA EONET v3`. |
| `retrieval_timestamp` | ISO datetime | API retrieval time. |
| `additional_fields` | object | Unknown event fields preserved from the raw response. |

## Category object

| Field | Type | Description |
| --- | --- | --- |
| `id` | string or null | EONET category ID, for example `wildfires`. |
| `title` | string or null | Category title. |
| `link` | string or null | Category link if supplied. |
| `description` | string or null | Category description if supplied. |
| `layers` | string or null | Category layers link if supplied. |
| extra fields | any | Any additional category fields returned by the API. |

## Source object

| Field | Type | Description |
| --- | --- | --- |
| `id` | string or null | Source identifier, for example `IRWIN` or `GDACS`. |
| `url` | string or null | Source record URL. |
| extra fields | any | Any additional source fields returned by the API. |

## Normalized geometry observation

| Field | Type | Description |
| --- | --- | --- |
| `date` | string or null | Observation date/time exactly as supplied, including timezone. |
| `type` | string or null | Geometry type, normally `Point` or `Polygon`. |
| `coordinates` | array or null | Longitude-first WGS84 coordinates. |
| `magnitude_value` | number or null | Magnitude value attached to this observation. |
| `magnitude_unit` | string or null | Magnitude unit. |
| `magnitude_description` | string or null | Magnitude description. |
| `is_valid_geometry` | boolean | Whether structure and coordinate ranges validated. |
| `validation_errors` | array of strings | Validation errors; invalid data is preserved, not silently dropped. |
| `validation_warnings` | array of strings | Non-fatal warnings, such as an unclosed ring. |
| `additional_fields` | object | Unknown geometry fields preserved from the raw response. |

## Original event reference

| Field | Type | Description |
| --- | --- | --- |
| `event_id` | string | Original EONET event ID. |
| `api_endpoint` | string | Full request URL used for retrieval. |
| `raw_response_path` | string or null | Path to the exact preserved raw response. |
| `source_event_sha256` | string | Stable SHA-256 of the raw event representation, used for change detection. |

## Sync state

`sync_state.json` is keyed by native EONET event ID.

| Field | Type | Description |
| --- | --- | --- |
| `data_source` | string | Always `NASA EONET v3`. |
| `last_updated_at` | ISO datetime | Last synchronization update. |
| `events` | object | Map of event ID to sync entry. |

Each sync entry contains `event_id`, `title`, `first_seen_at`,
`last_retrieved_at`, `last_changed_at`, `status`, `content_sha256`,
`last_raw_response_path` and `last_normalized_path`.

## Missing and invalid data rules

- Missing optional event fields are `null` or `[]`; they are never invented.
- Missing magnitude information is `null`.
- Invalid coordinates remain present and are flagged in the geometry
  observation; they do not match a bbox filter.
- Duplicate event IDs are de-duplicated by retaining the first occurrence and
  reporting the duplicate ID.
- `status = unknown` is used when `closed` is absent; absence is not treated as
  evidence that an event is open.
- The raw response remains the authoritative source for all fields, including
  unknown fields not explicitly modelled here.
