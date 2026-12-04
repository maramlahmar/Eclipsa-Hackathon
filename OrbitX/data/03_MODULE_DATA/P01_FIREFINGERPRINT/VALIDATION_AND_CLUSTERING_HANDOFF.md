# P01 FireFingerprint: thermal validation handoff

**Scope:** Phase 1 only. This document records the validated thermal-observation
contract, the actual organizer-data validation result, and the decisions that
must be made before DBSCAN is implemented.

**Status:** validation complete; clustering not implemented.

## Authoritative inputs

| Input | Role |
|---|---|
| `data/01_RAW_DATA/08_ORGANIZER_DATA/TRACK2_EARTHWATCH/firms_thermal_detections_15000.csv` | Immutable organizer raw file. Read-only. |
| `data/02_PROCESSED_DATA/ORGANIZER/TRACK2_EARTHWATCH/firms_thermal_detections_normalized.csv` | Primary P01 thermal dataset. Read-only. |
| `.../firms_thermal_detections_rejected.csv` | Organizer-quarantined rows. Read-only. |
| `.../firms_thermal_detections_metadata.json` | Organizer provenance and counts. Read-only. |

The existing normalized and rejected files are **not rewritten**. Validation
writes new artifacts below `data/03_MODULE_DATA/P01_FIREFINGERPRINT/`.

## Reproduce

From the repository root:

```bash
python scripts/validate_p01_thermal.py
python -m pytest intelligence/fire/tests -q
```

Optional:

```bash
python scripts/validate_p01_thermal.py --no-reference-bbox
python scripts/validate_p01_thermal.py --fail-on-invalid
```

Artifacts:

- `firms_thermal_detections_validation_summary.json`
- `firms_thermal_detections_validation_issues.csv`
- `firms_thermal_detections_duplicate_groups.csv`

## Validated observation schema

The authoritative field contract remains
`data/04_DOCUMENTATION/DATA_CONTRACTS.md`. This is the P01 view used by the
validator.

| Field | Type | Null | Validation / meaning |
|---|---|---:|---|
| `detection_id` | string | no | Non-empty organizer identifier. Preserved exactly. Duplicate IDs are flagged, not removed. |
| `acq_datetime_utc` | ISO 8601 UTC string | no | Must match `YYYY-MM-DDTHH:MM:SSZ` and parse as UTC. |
| `acq_time_raw` | string | no | Original mixed-format timestamp. Debug/provenance only. |
| `latitude` | float | no | Finite WGS84 latitude in `[-90, 90]`. |
| `longitude` | float | no | Finite WGS84 longitude in `[-180, 180]`. |
| `frp_mw` | float | yes | Fire Radiative Power in MW. Empty is `frp_missing`; non-numeric/non-finite is invalid; negative values are investigation findings. |
| `confidence_raw` | string | yes | Original confidence value. |
| `confidence_class` | enum | no | `low`, `nominal`, `high` or `unknown`. |
| `confidence_score` | integer | yes | `0..100` ordinal or null. **Never a calibrated probability.** |
| `satellite` | string | yes | Organizer platform/sensor label; `UNKNOWN` is an investigation finding. |
| `daynight` | `D` / `N` | yes | Missing is an investigation finding; any other non-empty value is invalid. |
| `source_file` | string | no | Raw source filename; checked against the raw file when supplied. |
| `source_row_number` | integer | no | 1-based raw CSV row including header, so data rows start at 2. Must map to the same `detection_id` in the raw file. |
| `is_valid` | boolean | no | `True` in the normalized file, `False` in the rejected file. |
| `quality_flags` | JSON array string | no | Parsed as a JSON list of strings. Unknown organizer flags remain visible as investigation findings. |

### Validation statuses

| Status | Meaning |
|---|---|
| `valid` | Passes all hard checks and has no investigation finding. |
| `investigation_required` | Passes hard checks but has a retained quality, duplicate or coverage finding. |
| `invalid` | Fails at least one hard contract check. Must not be clustered as-is. |
| `rejected` | Row comes from the organizer rejected file; the organizer quarantine decision is preserved. |

Hard checks cover required values, coordinate parsing/ranges, timestamp format
and parsing, FRP parsing/finiteness, confidence class/score consistency,
day/night values, boolean parsing, source-row traceability and quality-flag JSON.
Investigation findings cover duplicate IDs/payloads, missing FRP, negative FRP,
missing confidence, missing/unknown satellite, missing day/night and points
outside the approximate Algeria reference box.

## Actual validation result

Inputs were validated with the organizer metadata and raw-file traceability.

| Measure | Result |
|---|---:|
| Raw organizer rows | 15,205 |
| Normalized rows | 15,200 |
| Rejected rows | 5 |
| `valid` | 12,384 |
| `investigation_required` | 2,816 |
| `invalid` in normalized file | **0** |
| `rejected` | 5 |

All 15,200 normalized rows remain `is_valid=True` in the organizer file. The
12,384/2,816 split is the stricter P01 quality classification: 2,816 rows are
retained and traceable but need review before they are used without caveats.
| Duplicate `detection_id` groups | 200 |
| Duplicate rows involved | 400 |
| Non-canonical duplicate rows | 200 |
| Raw source rows mapped | 15,205 / 15,205 |
| Source-row mismatches | 0 |
| Metadata checks | all consistent |
| Raw SHA-256 | `9e3ebf6e39916212370f6a6a8a005f1bedac62c47b7452a8450983a77c0ba043` |

### Normalized-file findings

| Finding | Count |
|---|---:|
| Missing FRP | 117 |
| Negative FRP (all `-999` sentinels) | 124 |
| Missing confidence | 602 |
| Missing day/night | 1,021 |
| `UNKNOWN` satellite | 1,008 |
| Duplicate `detection_id` rows | 400 (200 groups, all `FIRMS-KAB-*`) |
| Outside approximate Algeria reference bbox | 984 (all `FIRMS-NSE-*`) |

The 5 organizer-rejected rows have out-of-range coordinates and unparseable
timestamps, as documented. They are retained in the rejected dataset and are
never treated as clean observations.

### Important caveats

- The organizer data is **simulated/demo data**, not a live operational feed.
- `confidence_score` is an **ordinal indicator**, not a probability.
- The approximate Algeria reference bbox is a sanity check, not a national
  boundary. Points outside it remain in the data as investigation findings.
- The Geofabrik sample covers only an Algiers bbox; missing land-cover context
  must be reported as `unknown`, not inferred.
- Duplicate rows are byte-identical in payload. They are preserved so the
  clustering milestone can make an explicit canonical-row decision.

## Open decisions before DBSCAN

No clustering, incident scoring or ML classifier has been implemented. The next
milestone needs explicit approval for the following.

1. **Coordinate metric.** Use Haversine great-circle distance on WGS84
   coordinates, or project to a local equal-area CRS before Euclidean DBSCAN.
   Recommendation: Haversine in a metric-aware implementation, with an
   equal-area projection check for cluster centroids.
2. **`eps` radius.** Candidate values are 2, 5 and 10 km. The choice should
   reflect the expected footprint of one thermal anomaly, the satellite pixel
   size and the 4-hypothesis investigation scale. Report sensitivity rather
   than presenting one radius as truth.
3. **`min_samples`.** Candidate values are 2, 3 and 5. A value of 2 makes every
   pair a cluster; 3+ is more conservative. Choose alongside `eps`, not in
   isolation.
4. **Temporal window.** Decide whether clusters are spatial-only or
   spatio-temporal (`1h`, `3h`, `6h`, `24h`). Organizer detections span
   `2026-11-26T23:07:30Z` to `2026-11-30T23:59:56Z`; a time window is required
   to avoid merging unrelated days.
5. **Duplicate policy.** Recommendation: cluster one canonical row per
   duplicate group (lowest `source_row_number`), keep the duplicate count as
   evidence, and never double-weight an identical observation. This needs
   approval because the contract calls `detection_id` the primary key while the
   organizer file contains 200 duplicate groups.
6. **FRP missing/negative policy.** Recommendation: keep missing FRP as
   `unknown`; convert the `-999` sentinel to null only in a documented
   clustering view; do not impute. Decide whether FRP is a cluster weight,
   centroid feature, or display-only attribute.
7. **Confidence policy.** Recommendation: do not hard-filter on confidence
   because it is ordinal and mixed-scale. Report cluster sensitivity by
   confidence class; never present it as a probability.
8. **Satellite and day/night handling.** Decide whether detections from
   different satellites can join one cluster when they are close in space and
   time, and whether day/night is a cluster attribute or a split dimension.
9. **Noise and cluster acceptance.** Define the DBSCAN noise label, minimum
   cluster size, and the criteria for promoting a cluster to a P01 candidate
   incident. Noise must remain in the output with a reason.
10. **Study-area policy.** Decide whether the 984 points outside the approximate
    Algeria box are excluded, retained with a flag, or treated as a separate
    review stratum. Recommendation: retain and flag; do not silently drop.
11. **Hypothesis evidence.** Decide which cluster features feed the four P01
    hypotheses, and which fields remain `unknown` because the supplied data does
    not support them (for example industrial recurrence or exact land cover).
12. **Context joins.** Define the join rules to EONET events and the Geofabrik
    sample layers, including the Algiers-only coverage limitation.
13. **Cluster output schema.** At minimum: cluster ID, member detection IDs,
    source-row traceability, time range, centroid, radius/spread, member count,
    satellite mix, confidence mix, FRP availability, duplicate-group count, noise
    reason and `requires_human_review`.

## Acceptance criteria for the next milestone

- No normalized `invalid` row enters clustering.
- The duplicate canonical-row policy is documented and tested.
- `eps`, `min_samples` and the temporal window are configured, not hard-coded
  silently.
- Every cluster is traceable to organizer `detection_id` and
  `source_row_number`.
- Noise is retained and labeled.
- Confidence is never described as probability.
- The output explicitly marks `unknown` where the supplied data does not support
  a conclusion.
