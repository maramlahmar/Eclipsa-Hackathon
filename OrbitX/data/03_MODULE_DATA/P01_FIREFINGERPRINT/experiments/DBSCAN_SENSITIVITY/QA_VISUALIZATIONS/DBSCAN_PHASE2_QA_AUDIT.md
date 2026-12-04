# DBSCAN Phase 2.1 — Independent QA Audit

**Audit scope:** independently reproduce the P01 FireFingerprint DBSCAN sensitivity results, inspect Phase 1 source validation and traceability, compare candidate spatial footprints, and run correctness tests. All audit artifacts are in this directory. The existing implementation, normalized input, and Phase 1/2 experiment outputs were left unchanged.

## Recommendation

**Approve the Phase 2.1 audit and accept the Phase 2 sensitivity results as reproducible experimental evidence.** The custom NumPy implementation matched an independent scikit-learn Haversine DBSCAN run for all 36 configurations, and the assignment, traceability, and cluster-summary checks passed.

Treat the three reviewed configurations as candidates for continued evaluation, not as an operational incident rule. A 5 km `eps` is the local neighborhood distance; density reachability can produce clusters whose overall footprint is larger. The 24-hour candidate has a largest cluster of 1,070 detections and a maximum centroid radius of 8.46 km. No single configuration is selected or promoted by this audit.

The focused Phase 1 and Phase 2 tests passed. The wider `intelligence/fire/tests` suite had one failure in an unrelated ingestion-service test while replacing a temporary file under the sandbox temp path. That keeps the broader suite non-green and should be rerun in the normal project environment before treating the whole package as fully green. No Phase 3 work was performed.

## Inputs and integrity

- Normalized dataset: `data/02_PROCESSED_DATA/ORGANIZER/TRACK2_EARTHWATCH/firms_thermal_detections_normalized.csv`
- SHA-256 independently calculated: `5ba0a1168c4ed0f12d414749992e48d99d2529e1c99686be69dae6c3a24ded0d`
- SHA-256 in experiment metadata: identical.
- Normalized rows: **15,200**; canonical observations: **15,000**.
- Duplicate IDs: **200 groups**, each with identical payloads; conflicting duplicate groups: **0**.
- Traceability: all **15,200** normalized source rows map to their original detection IDs; canonical flags and row references select the lowest source row per detection ID. All 540,000 assignment rows refer to the 15,000 canonical source rows.
- Approximate reference-box observations retained and flagged: **984**. Across the full experiment, **89 of 8,736** cluster-summary rows contain out-of-box observations (182 cluster memberships across configurations). The three candidates below have none.

## Implementation review and independent reproduction

The reviewed implementation converts `[latitude, longitude]` from degrees to radians, uses the Haversine angular distance, converts `eps_km` with `eps_km / 6371.0088`, counts each point itself toward `min_samples`, expands density-reachable neighborhoods, and keeps noise as label `-1`. Fixed UTC windows use half-open intervals. These choices are consistent with DBSCAN and the documented experiment contract.

The independent audit rebuilt canonical rows from the normalized input and used scikit-learn `DBSCAN(metric="haversine")` as a separate reference implementation. For all **36/36 configurations**, cluster membership partitions and noise source rows matched the saved assignments. Cluster label numbers were compared by membership partition, so the check does not depend on implementation-specific label numbering.

Verified output totals and invariants:

- **540,000 assignments**: 15,000 canonical rows in each of 36 configurations.
- Noise label `-1`, `is_noise`, and saved noise counts agree; no rows are excluded.
- The 36-row sensitivity summary matches independent cluster, noise, window, min/median/max cluster-size, and percentage calculations.
- All **8,736 cluster summaries** match assignment member counts, centroids, coordinate bounds, maximum centroid radii, first/last timestamps, FRP/confidence counts, satellite/day/night distributions, investigation counts, and out-of-box counts.
- All **15,200 traceability rows** match normalized source-row-to-ID mappings and duplicate canonicalization.

No defect requiring a change to `clustering.py` or `organizer.py` was found. Those source files and the existing Phase 1/2 outputs were not modified.

## Candidate footprint comparison

The candidates hold `eps=5 km` and `min_samples=3` constant, and compare 1-hour, 6-hour, and 24-hour UTC windows. The 1-hour and 24-hour cases expose short-window fragmentation and daily merging; 6 hours provides a middle comparison. Footprint radii are maximum great-circle distances from each cluster's arithmetic latitude/longitude centroid. Bounding-box spans are approximate great-circle spans at the cluster's latitude.

| Configuration | Clusters | Clustered | Noise | Noise % | Largest cluster | 95th percentile radius (km) | Maximum radius (km) | Largest approx. bbox (km, W × H) | Clusters with out-of-box points |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `eps5km_ms3_win1h` | 583 | 11,962 | 3,038 | 20.25% | 57 | 4.95 | 6.85 | 10.77 × 10.69 | 0 |
| `eps5km_ms3_win6h` | 101 | 11,997 | 3,003 | 20.02% | 282 | 5.87 | 6.85 | 11.20 × 10.87 | 0 |
| `eps5km_ms3_win24h` | 26 | 11,997 | 3,003 | 20.02% | 1,070 | 7.50 | 8.46 | 13.00 × 13.34 | 0 |

The 1-hour window yields many more compact clusters. The 6-hour window reduces fragmentation with only a small increase in the 95th percentile radius. The 24-hour window produces far fewer clusters and a much larger maximum component. In every candidate, some connected clusters extend beyond the 5 km neighborhood radius because DBSCAN can chain neighboring observations. The 24-hour candidate therefore needs particular care if clusters are interpreted as single candidate incidents.

## Tests

- Focused Phase 1 organizer, Phase 2 clustering, and additional audit correctness tests: **47 passed**.
- Added independent correctness cases cover transitive density reachability, high-latitude longitude distance, anti-meridian wrap, coincident points/noise, antipodal distance bounds, and distance symmetry.
- Broader `python -m pytest intelligence/fire/tests -q`: **52 passed, 1 failed**. The failure was `test_ingest_all_discovers_products` in `test_service.py`; it raised `FileNotFoundError` during `os.replace` of a temporary gzip output under the sandbox-managed temp directory. This test is outside the organizer/clustering audit scope and did not modify project datasets.

## Phase 2.1 close-out

### Requested candidate comparison

The original requested set is now included alongside the earlier 1-hour, 6-hour, and 24-hour comparison. The earlier comparison CSV and maps were retained unchanged. The 6-hour configuration overlaps both sets and is labeled in each set in the new combined file.

| Candidate | Config ID | Clusters | Clustered | Noise | Noise % | Largest cluster | 95th percentile radius (km) | Maximum radius (km) | Largest approx. bbox (km, W × H) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A | `eps5km_ms3_win3h` | 201 | 11,997 | 3,003 | 20.02% | 147 | 5.46 | 7.03 | 11.20 × 10.69 |
| B | `eps5km_ms3_win6h` | 101 | 11,997 | 3,003 | 20.02% | 282 | 5.87 | 6.85 | 11.20 × 10.87 |
| C | `eps2km_ms3_win3h` | 233 | 11,979 | 3,021 | 20.14% | 147 | 5.20 | 6.07 | 9.97 × 10.24 |

All three requested geographical maps were generated with new filenames, including a separate 6-hour map so the original 6-hour map remains intact. The 2 km candidate yields more clusters and slightly more noise than the 5 km / 3-hour candidate. The 6-hour case reduces cluster count and increases the maximum cluster size while preserving nearly the same noise rate. Cluster footprints can exceed `eps` because density-connected observations chain together.

### Quality-stratified diagnostics

The original 36 configurations used all canonical observations. The earlier audit did not include filtered-population comparisons. The close-out independently recomputed the full 36-configuration grid for three cohorts (**108 configuration/cohort runs**) without changing the original configuration set or its saved outputs. All-population results matched the original 36-row summary.

| Cohort | Exclusion | Observations per run |
| --- | --- | ---: |
| All canonical | None | 15,000 |
| Outside-box excluded | 984 observations outside approximate reference bbox | 14,016 |
| Investigation excluded | 2,616 `investigation_required` observations | 12,384 |

Requested-candidate outcomes by cohort:

| Candidate | Cohort | Clusters | Clustered | Noise | Noise % | Largest cluster |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| A | All canonical | 201 | 11,997 | 3,003 | 20.02% | 147 |
| A | Outside-box excluded | 201 | 11,997 | 2,019 | 14.40% | 147 |
| A | Investigation excluded | 201 | 11,692 | 692 | 5.59% | 145 |
| B | All canonical | 101 | 11,997 | 3,003 | 20.02% | 282 |
| B | Outside-box excluded | 101 | 11,997 | 2,019 | 14.40% | 282 |
| B | Investigation excluded | 101 | 11,692 | 692 | 5.59% | 263 |
| C | All canonical | 233 | 11,979 | 3,021 | 20.14% | 147 |
| C | Outside-box excluded | 233 | 11,979 | 2,037 | 14.53% | 147 |
| C | Investigation excluded | 233 | 11,672 | 712 | 5.75% | 145 |

In these three requested configurations, excluding the out-of-box observations lowers noise by exactly 984 and leaves cluster counts unchanged: those observations were noise in these candidates. Excluding investigation-required observations removes core and border members as well as noise; resulting cluster counts remain stable, while maximum cluster sizes fall modestly. These are sensitivity diagnostics, not a recommendation to discard flagged source records.

### Broader test failure follow-up

The exact failing test was `intelligence/fire/tests/test_service.py::test_ingest_all_discovers_products`. It failed again inside the sandbox at `intelligence/fire/storage.py:208` during `os.replace(temporary, target)`, raising `FileNotFoundError [WinError 3]` for a temporary/output path under the sandbox-managed pytest temp directory. The complete sandbox traceback is in [test_service_sandbox_failure_traceback.txt](test_service_sandbox_failure_traceback.txt).

The same exact test command was rerun outside the sandbox in the project virtual environment and **passed (1 passed in 0.12s)**. It does not reproduce outside the sandbox. This evidence points to sandbox temp-path behavior rather than an ingestion-service defect; no unrelated ingestion code was changed.

### Close-out integrity

- The normalized CSV SHA-256 remains `5ba0a1168c4ed0f12d414749992e48d99d2529e1c99686be69dae6c3a24ded0d`, matching experiment metadata.
- The close-out runner hashed the original normalized CSV, assignments, summaries, traceability, duplicate inspection, experiment metadata/report, prior audit outputs/maps, and both P01 implementation files before and after computation; all hashes matched. Digests are recorded in `original_artifact_hashes_closeout.json` and `phase2_closeout_results.json`.
- The original assignments SHA-256 is `febffbfda5f6f9bc603b94fa8c2843762736188f29b03bd839aa78e89835b930`; the original metadata SHA-256 is `c2cbb443c4c5eb4043e1722e74179f003f7b0f016830434869d2b6eca38bceb9`.
- No P01 implementation files, normalized dataset, or Phase 2 experiment outputs were modified. Only the requested QA report and newly named close-out artifacts were written.
- Phase 3 was not started.

## Audit artifacts

- `audit_dbscan_phase2.py` — reproducible read-only audit runner; writes only to this directory.
- `test_dbscan_phase2_audit.py` — additional algorithm correctness tests.
- `independent_36_config_verification.csv` — per-configuration reproduction checks.
- `candidate_cluster_footprints.csv` — per-cluster spatial footprint metrics for the three candidates.
- `candidate_configuration_comparison.csv` — candidate comparison metrics.
- `phase2_audit_results.json` — machine-readable audit totals and candidate results.
- `candidate_configuration_comparison.svg` — compact candidate metric comparison chart.
- `eps5km_ms3_win1h_geographical_footprint.svg`
- `eps5km_ms3_win6h_geographical_footprint.svg`
- `eps5km_ms3_win24h_geographical_footprint.svg`
- `phase2_closeout.py` — close-out recomputation runner; refuses to overwrite existing close-out files.
- `candidate_configuration_comparison_6_candidates.csv` and `.svg` — new combined comparison that preserves the prior rows and adds candidates A/B/C.
- `candidate_cluster_footprints_requested.csv` — cluster-level footprints for A/B/C.
- `quality_stratified_diagnostics_108_runs.csv` — the 36 configurations over all three cohorts.
- `quality_stratified_candidate_diagnostics.csv` — cohort comparisons for the six candidate-set entries.
- `phase2_closeout_results.json` and `original_artifact_hashes_closeout.json` — close-out results and original-file integrity digests.
- `eps5km_ms3_win3h_geographical_footprint_requested.svg`
- `eps5km_ms3_win6h_geographical_footprint_requested.svg`
- `eps2km_ms3_win3h_geographical_footprint_requested.svg`
- `test_service_sandbox_failure_traceback.txt` — full sandbox test failure traceback and pass/fail context outside the sandbox.

\n