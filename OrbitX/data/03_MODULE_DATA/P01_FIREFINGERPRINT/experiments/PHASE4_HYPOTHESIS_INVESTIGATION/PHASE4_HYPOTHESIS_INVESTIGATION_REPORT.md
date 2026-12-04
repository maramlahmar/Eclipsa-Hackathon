# Phase 4 Hypothesis Investigation Report

## Run summary

- Phase 3 temporal events assessed: 7.
- Event/hypothesis assessments: 28 (four per event).
- Phase 3 clustered observations retained with traceability: 11997.
- DBSCAN noise observations retained separately and unassigned to events: 3003.
- Traceable evidence findings: 167.
- Protected Phase 1/2/3 input integrity verified: True.

## Event-by-hypothesis status

| Event | H1 WILDFIRE | H2 AGRICULTURAL_BURNING | H3 INDUSTRIAL_HEAT | H4 ISOLATED_ANOMALY |
|---|---|---|---|---|
| P01-TEMP-00001 | SUPPORTED_BY_EVIDENCE | WEAK_EVIDENCE | WEAK_EVIDENCE | WEAK_EVIDENCE |
| P01-TEMP-00002 | WEAK_EVIDENCE | WEAK_EVIDENCE | WEAK_EVIDENCE | CONTRADICTED_BY_EVIDENCE |
| P01-TEMP-00003 | SUPPORTED_BY_EVIDENCE | WEAK_EVIDENCE | WEAK_EVIDENCE | CONTRADICTED_BY_EVIDENCE |
| P01-TEMP-00004 | WEAK_EVIDENCE | WEAK_EVIDENCE | WEAK_EVIDENCE | CONTRADICTED_BY_EVIDENCE |
| P01-TEMP-00005 | SUPPORTED_BY_EVIDENCE | WEAK_EVIDENCE | WEAK_EVIDENCE | CONTRADICTED_BY_EVIDENCE |
| P01-TEMP-00006 | SUPPORTED_BY_EVIDENCE | WEAK_EVIDENCE | WEAK_EVIDENCE | CONTRADICTED_BY_EVIDENCE |
| P01-TEMP-00007 | SUPPORTED_BY_EVIDENCE | WEAK_EVIDENCE | WEAK_EVIDENCE | CONTRADICTED_BY_EVIDENCE |

Statuses describe the supplied evidence only. Multiple hypotheses remain possible. No probability, calibrated confidence, final ranking, or classifier is produced.

## Data sources and coverage

- Phase 1 normalized organizer thermal observations, cross-checked by detection ID and canonical source row.
- Phase 2 assignments/cluster summaries through the Phase 3 event, cluster-node, membership, noise, and event-window outputs.
- `algeria_geofabrik_processed.gpkg`, actual processed file, layers `forests`, `landuse`, and `settlements`; source and processing provenance are recorded in the accompanying metadata. It is incomplete OSM coverage, not an authoritative land-cover or industrial-facility inventory.
- Organizer EONET-like context: 5,000 records, explicitly curated/simulated and not live. Matching wildfire-category geometries are weak contextual evidence, not independent confirmation.
- Normalized thermal observations cover 2026-11-26 23:07:30+00:00 through 2026-11-30 23:59:56+00:00 UTC; curated EONET-like geometry dates cover 2026-11-27 00:00:00+00:00 through 2026-12-01 00:00:00+00:00 UTC.
- The documented 5.7 MB Algiers sample GeoPackage was inspected but not used for event matches because none of the seven event mean centers fell inside its sample bbox. The broader processed GeoPackage was present and used for positive matches only. Its layer extents and feature counts are recorded in `phase4_input_integrity.json`.
- Historical NASA FIRMS is not used as corroboration because its available processed archive is temporally different from the Phase 1 observations.

## Method and interpretation

Rules and thresholds are recorded in `phase4_investigation_rules.json`. Context proximity uses 2.0 km for OSM features and 5.0 km plus a 24.0 hour temporal tolerance for curated event context.
Geographic distances are calculated after projecting each candidate into the local UTM zone selected for the observation centroid. Only positive nearby mapped features generate land-context findings. Missing features, out-of-coverage locations, and absent facility inventories remain unknown; none are used as contradiction evidence.
FRP summaries are descriptive measurements. Confidence remains ordinal. Quality flags, investigation-required status, duplicate groups, detection IDs, canonical source rows, all duplicate source-row lists, and cluster references are preserved in evidence traceability. Identical duplicate rows are not counted as independent thermal activity.
The isolated-anomaly hypothesis receives review evidence from quality indicators and sparse-event rules; repeated temporal observations can contradict a strictly isolated interpretation. Quality flags are not proof of a physical anomaly.
No event is called a confirmed wildfire. A curated EONET match, mapped vegetation, agricultural land-use, or industrial land-use does not establish the source of heat. Phase 3 non-reobservation is not interpreted as extinguishment.

## Actual contextual findings

| Event | Nearby forest features | Nearby agricultural land-use | Nearby industrial land-use | Curated wildfire-category matches |
|---|---:|---:|---:|---:|
| P01-TEMP-00001 | 11 | 9 | 1 | 0 |
| P01-TEMP-00002 | 0 | 0 | 0 | 0 |
| P01-TEMP-00003 | 2 | 0 | 7 | 0 |
| P01-TEMP-00004 | 0 | 0 | 21 | 0 |
| P01-TEMP-00005 | 3 | 1 | 10 | 0 |
| P01-TEMP-00006 | 3 | 0 | 0 | 0 |
| P01-TEMP-00007 | 2 | 1 | 0 | 0 |

Counts report mapped matches within configured distances. A zero count is not evidence that the real-world feature is absent.

## Limitations and integration

- The organizer thermal source is a simulated/demo dataset. This engine is rule-based and does not establish real incidents.
- OSM tags are community-mapped; industrial land-use is not proof of an operating facility or heat source, and agricultural land-use is not proof of burning.
- The processed Geofabrik layers have geographic gaps and are not an authoritative national inventory. Positive matches are traceable; negative spatial results remain unknown.
- EONET-like records are curated/simulated. They must not be described as live or independent.
- Phase 5 may define calibrated ranking/decision logic only after review; this Phase 4 output contains statuses and evidence, not scores or priorities.
- P02/P03 integration should consume event IDs and evidence references without treating any status as a confirmed incident.

## Generated outputs

- `event_hypothesis_assessments.csv` — one row for every event/hypothesis pair.
- `hypothesis_evidence_traceability.csv` — rule-level findings and source detection/row/context references.
- `event_context_summary.csv` — temporal, FRP, quality, duplicate, footprint, and nearby-context measures.
- `unassigned_noise_observations.csv` — all DBSCAN noise retained without an invented event link.
- `phase4_investigation_rules.json` and `phase4_input_integrity.json`.
- `phase4_hypothesis_matrix.svg` and `phase4_evidence_counts.svg`.
- `PHASE4_HYPOTHESIS_INVESTIGATION_REPORT.md`.
