# NASA EONET organizer dataset audit

**Audit date:** 2026-12-04 (UTC)  
**Dataset:** `data/01_RAW_DATA/02_NASA_EONET/HISTORICAL/eonet_curated_events_5000.json`  
**Size:** 1,222,112 bytes  
**SHA-256:** `3e84a33d5e23b2fe62206c4e0838152377e66fa6d72a6bb7dcc79f972f5eec91`  
**JSON validity:** valid UTF-8 JSON  
**Modification status:** read-only audit; the original file was not changed.

> **Provenance conclusion:** the file is structurally EONET-like but is **not an
> authentic NASA EONET export**. It appears to be a synthetic test fixture. It
> must not be presented as authoritative NASA data or used as operational
> wildfire evidence.

## 1. Dataset overview

| Item | Result |
| --- | --- |
| Top-level type | JSON object |
| Top-level keys | `title`, `events` |
| Top-level title | `Curated Orbital Hazard Events Feed` |
| Missing official top-level fields | `description`, `link` |
| Total events | **5,000** |
| Event ID range | `EONET_10000` to `EONET_14999` |
| Event IDs sequential | Yes, all 5,000 numeric IDs are contiguous |
| Duplicate event IDs | **0** |
| Events with categories | 5,000 |
| Events with multiple categories | 0 |
| Events with geometry | 5,000 |
| Events with multiple geometry observations | **0** |
| Events without geometry | 0 |
| Observation records | 5,000 |
| Earliest observation | `2026-11-27T00:00:00Z` |
| Latest observation | `2026-12-01T00:00:00Z` |

### Event fields present

| Field | Present | Missing | JSON type |
| --- | ---: | ---: | --- |
| `id` | 5,000 | 0 | string |
| `title` | 5,000 | 0 | string |
| `categories` | 5,000 | 0 | array |
| `geometry` | 5,000 | 0 | array |
| `description` | 0 | 5,000 | absent |
| `link` | 0 | 5,000 | absent |
| `closed` | 0 | 5,000 | absent |
| `sources` | 0 | 5,000 | absent |

No event contains `magnitudeValue`, `magnitudeUnit` or
`magnitudeDescription`. No geometry observation contains those fields either.

## 2. Category distribution

| Category ID | Title | Event memberships | Share |
| --- | --- | ---: | ---: |
| `wildfires` | Wildfires | **1,288** | 25.76% |
| `floods` | Floods | 1,275 | 25.50% |
| `severeStorms` | Severe Storms | 1,225 | 24.50% |
| `dustHaze` | Dust and Haze | 1,212 | 24.24% |
| **Total memberships** | | **5,000** | 100% |

- Every event has exactly one category.
- **Wildfire events: 1,288.**
- The live official `/categories` endpoint currently returns **13 categories**.
  The organizer file contains only four of them.
- Category objects contain only `id` and `title`; the official category objects
  can also contain `link`, `description` and `layers`.

## 3. Geometry distribution

| Geometry type | Observations | Events containing type |
| --- | ---: | ---: |
| Point | **3,789** | 3,789 |
| Polygon | **1,211** | 1,211 |
| Other | 0 | 0 |
| **Total** | **5,000** | **5,000** |

- Every event has exactly one geometry observation.
- No event has multiple geometry observations.
- Every Polygon has one ring with five positions, is explicitly closed, and is
  an axis-aligned rectangle (two distinct longitudes and two distinct
  latitudes). This is strong evidence of synthetic generation.
- No invalid coordinates or invalid geometry structures were found.
- All 5,000 geometry observations have a parseable, timezone-bearing ISO 8601
  `date`; none are missing or invalid.
- Geometry fields present: `date` (string), `type` (string), `coordinates`
  (array). Official magnitude fields are absent.

## 4. Geographic distribution

Initial Algeria filter:

- Minimum longitude: `-8.7`
- Minimum latitude: `18.9`
- Maximum longitude: `12.0`
- Maximum latitude: `37.1`
- EONET API order: `min_lon,max_lat,max_lon,min_lat` =
  `-8.7,37.1,12,18.9`

Method: a Point is counted when its coordinate lies inside the box. A Polygon is
counted when its outer ring intersects the box (vertex inside, box corner inside
the polygon, or ring/box edge intersection). This is an initial bounding-box
filter, not exact national-boundary intersection.

| Result | Events |
| --- | ---: |
| Inside Algeria bounding box | **3,381** |
| Outside Algeria bounding box | **1,619** |
| No usable geometry | 0 |
| **Total** | **5,000** |
| Wildfire events inside the bounding box | **861** |

**Important limitation:** the 3,381 inside-box events are not proven to lie
inside Algeria's actual national boundary. A bounding-box match can include
neighbouring countries or offshore locations. Exact national-boundary filtering
is **not implemented** because no verified Algerian boundary dataset was found
in the project.

## 5. Data-quality findings

| Check | Result |
| --- | --- |
| Valid JSON | Yes |
| Duplicate event IDs | 0 |
| Missing required event fields (`id`, `title`, `categories`, `geometry`) | 0 |
| Missing optional official fields | `description`, `link`, `closed`, `sources` on all 5,000 events |
| Missing magnitude fields | `magnitudeValue`, `magnitudeUnit`, `magnitudeDescription` on all 5,000 observations |
| Invalid coordinates | 0 |
| Invalid geometry structure | 0 |
| Missing geometry dates | 0 |
| Invalid geometry dates | 0 |
| Events with multiple observations | 0 |
| Polygon rings not closed | 0 |
| Category objects missing `id` or `title` | 0 |
| Source objects | 0 (field absent everywhere) |

## 6. Differences from the official EONET v3 schema

The comparison below uses the live official API response observed on
2026-12-04. EONET is a live catalogue, so the exact category list and event
population change over time.

| Area | Organizer dataset | Official EONET v3 |
| --- | --- | --- |
| Top-level title | `Curated Orbital Hazard Events Feed` | Typically `EONET Events` |
| Top-level `description` | Missing | Present |
| Top-level `link` | Missing | Present |
| Event `description` | Missing on all events | Present, sometimes `null` |
| Event `link` | Missing on all events | Present |
| Event `closed` | Missing on all events | Present; `null` for open or timestamp for closed |
| Event `sources` | Missing on all events | Present array of source objects |
| Source objects | None | `id`, `url`, sometimes extra fields |
| Geometry magnitude fields | Missing on all observations | Often present on geometry observations |
| Category objects | Only `id`, `title` | Can include `link`, `description`, `layers` |
| Category catalogue | 4 categories | 13 categories at audit time |
| Event IDs | `EONET_10000` … `EONET_14999`, sequential | Real catalogue IDs, not a generated contiguous block |
| Titles | All 5,000 match `<Category> Event Sector N` | Real place/source-specific titles |
| Temporal coverage | Five days only: 2026-11-27 to 2026-12-01 | Catalogue spans years |
| Geometry observations | Exactly one per event | Events may have many observations over time |
| Polygon form | All 1,211 are closed 5-position rectangles | Source-dependent, often detailed perimeters/footprints |
| Point/Polygon types | Only Point and Polygon | Point and Polygon are common; other structures may appear |

### Structural compatibility

The file is **parser-compatible for the core spatial subset**:

- top-level `events` array;
- `id`, `title`, `categories`, `geometry`;
- geometry `date`, `type`, `coordinates` in longitude-first WGS84 order;
- Point and Polygon geometry.

It is **not schema-complete** and must not be treated as a faithful NASA export.

## 7. Provenance assessment

The following evidence indicates synthetic origin:

1. The top-level title is a generic synthetic label, not the official EONET
   title.
2. Event IDs are a perfectly contiguous block from `EONET_10000` to
   `EONET_14999`.
3. All 5,000 titles follow a small generated pattern ending in
   `Event Sector N`.
4. Only four categories are represented, with roughly uniform counts.
5. The entire dataset covers only five days.
6. Every event has exactly one geometry observation.
7. All 1,211 polygons are identical in structure: one closed five-position
   axis-aligned rectangle.
8. All source, magnitude, description, link and closure fields are absent.
9. The live official API returns a different top-level shape, real event IDs,
   real titles, source objects, closure fields and magnitude fields.

**Conclusion:** treat this file as a **synthetic parser/normalization fixture**
or organizer-provided sample. Do not use it as real NASA EONET data.

## 8. Recommendations for preprocessing

1. Keep the original file immutable under `HISTORICAL/`; never overwrite it.
2. Record its SHA-256 in downstream manifests and label derived datasets as
   synthetic/organizer-provided.
3. Do not use this file for operational wildfire decisions, event counts or
   model training claims that require real NASA events.
4. Use the official NASA EONET v3 API for authoritative dynamic data; verify
   the category catalogue through `/categories`.
5. Preserve missing optional fields as `null` or `[]`; do not invent
   descriptions, sources, closure times or magnitudes.
6. Keep every geometry observation and validate coordinates rather than
   dropping malformed observations.
7. Treat Polygon geometry as a contextual footprint, not a precise fire
   perimeter.
8. Apply exact national-boundary filtering only after a verified boundary
   dataset is added; bbox membership alone is insufficient.
9. De-duplicate by native event ID while retaining all observations for that
   event.
10. When using the synthetic dataset for tests, split by event ID to avoid
    leakage and clearly separate it from official API snapshots.

## 9. Reproduction

The audit is reproducible with:

```bash
python scripts/audit_eonet_dataset.py
python scripts/audit_eonet_dataset.py --json --output audit.json
```

The script is read-only and does not modify the organizer dataset.
