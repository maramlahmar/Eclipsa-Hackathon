# P01 FireFingerprint — DBSCAN Sensitivity Report

## Scope

This report documents Phase 2 of P01 FireFingerprint: a reproducible Haversine DBSCAN sensitivity experiment on organizer FIRMS thermal detections. Clusters are **candidate thermal groupings**, not confirmed wildfire incidents. No hypothesis scoring, incident confirmation, production alerting, or cross-window cluster merging is performed in this phase.

## Data and Validation

- Input dataset: `C:\Users\PC\Eclipsa-Hackathon\OrbitX\data\02_PROCESSED_DATA\ORGANIZER\TRACK2_EARTHWATCH\firms_thermal_detections_normalized.csv`
- Input SHA-256: `5ba0a1168c4ed0f12d414749992e48d99d2529e1c99686be69dae6c3a24ded0d`
- Generated (UTC): `2026-12-04T09:03:32Z`
- Earth radius: `6371.0088` km
- Reference bbox: `[-8.75, 18.9, 12.05, 37.15]` (approximate sanity check only)

### Observation counts

- normalized_rows: 15200
- canonical_observations: 15000
- eligible_canonical_observations: 15000
- excluded_canonical_observations: 0
- investigation_required_canonical: 2616
- outside_reference_bbox_canonical: 984
- duplicate_groups: 200
- identical_duplicate_groups: 200
- conflicting_duplicate_groups: 0

## Haversine DBSCAN Methodology

- Coordinates converted from degrees to radians using `numpy.radians`.
- Coordinates passed as `[latitude_radians, longitude_radians]`.
- `eps_rad = eps_km / earth_radius_km`.
- Haversine DBSCAN executed with a pure-numpy implementation (scikit-learn is installed but its native extension import is blocked by application control in this runtime); Euclidean distance on lat/lon degrees is never used.
- DBSCAN label `-1` is noise; noise observations are retained in assignments.

## Temporal Windows

- Fixed, non-overlapping UTC windows anchored to 00:00:00Z.
- Window rule: `[window_start, window_start + window_hours)`.
- 24-hour windows correspond to UTC calendar days.
- DBSCAN is run independently within each window; no cross-window merging.
- Limitation: detections near temporal boundaries may be separated.

## Duplicate Handling

- Duplicate `detection_id` groups were reinspected before clustering.
- Identical-payload groups: one deterministic canonical observation per group (lowest `source_row_number`).
- Conflicting-payload groups: flagged for investigation, not silently discarded.
- Traceability mapping preserves all original `source_row_number` references.

| detection_id | group_size | source_row_numbers | canonical_source_row_number | payload_identical | conflicting_columns | payload_sha256_canonical |
| --- | --- | --- | --- | --- | --- | --- |
| FIRMS-KAB-00003 | 2 | 7245|8257 | 7245 | True |  | 9202c81c226836b4d38ac0af71277cfcde01fa76ebb38bea66eb08452ca1ed7d |
| FIRMS-KAB-00004 | 2 | 5609|9590 | 5609 | True |  | d0d3a118573bef5b9871c2018457ac98945c6db90acf2a6f072892f7c5e372b9 |
| FIRMS-KAB-00006 | 2 | 7026|14171 | 7026 | True |  | 507ee716ca43269920ead8af35458ab5fbbab6876dd38ff3c0397cb17b93453d |
| FIRMS-KAB-00010 | 2 | 9878|11537 | 9878 | True |  | 8688818a67f3d586c921da2f9672a0b205d206a7188a91ef86f473f66235ef3b |
| FIRMS-KAB-00012 | 2 | 6086|13896 | 6086 | True |  | 08b56c232cb0b34fd3fb273b389d506214ec0bf3c9aac77fc0f11407f3610fd8 |
| FIRMS-KAB-00018 | 2 | 437|9923 | 437 | True |  | 9a4cc316d0b607362f82e667192f43e059b74bcf9c9affca2edfee25965e3c65 |
| FIRMS-KAB-00020 | 2 | 2251|7904 | 2251 | True |  | e2a5cd8be2a5f4b4b0f7df1cb400f988019dd3fed27d281e274ef20c390622f6 |
| FIRMS-KAB-00022 | 2 | 1831|1876 | 1831 | True |  | c326ff8b2fea2cc2e527e337815151b43d3ce4a5e432b1600aafa5dfe53f31dd |
| FIRMS-KAB-00032 | 2 | 4065|4357 | 4065 | True |  | 3d0964befe0b377bcc7baa4c596eb7c0c4ebdb0a9f803bd0bb33b10f369cb4fb |
| FIRMS-KAB-00033 | 2 | 5995|9547 | 5995 | True |  | 6696ddf14daee61112b00cd7afa4cd5124f71613352739bc8719b99148352ccc |
| FIRMS-KAB-00039 | 2 | 1159|14693 | 1159 | True |  | 04331e149da7c635647a3ef2b164d0144a9af11f0c9331edaa58eee84edd03df |
| FIRMS-KAB-00044 | 2 | 6114|7371 | 6114 | True |  | ece9827cdaff27e9ee27445a0641337940479d506b9dcf04cde0efd33be64dbc |
| FIRMS-KAB-00059 | 2 | 4060|10254 | 4060 | True |  | ad83fb9db11e7927726467d2aa4d8552de6b1b6b72d0bac461f433c75153a025 |
| FIRMS-KAB-00060 | 2 | 6976|12334 | 6976 | True |  | 70c0d538832736ce1005a40190fc5910862e4c6fb58fa3400b0a2ed9bf56db42 |
| FIRMS-KAB-00069 | 2 | 5786|13626 | 5786 | True |  | 4e3e37cc7b79e97acd658096c416f1c13009783caea61e40d43dae96e6fca007 |
| FIRMS-KAB-00074 | 2 | 7081|13828 | 7081 | True |  | 3e83a45cdbcfd714e2c82400d78fb467d056476522228ca248530a0cd9f59c55 |
| FIRMS-KAB-00075 | 2 | 4985|6919 | 4985 | True |  | f8d3c52cec4c1b3e2a9b1054c788de2df2408f26c9704250e7a51973fdd7e6e4 |
| FIRMS-KAB-00088 | 2 | 10130|11333 | 10130 | True |  | e4481ede33f8da84cfb50c542765791fdbfcde267db164de265c4e6fbc7557e6 |
| FIRMS-KAB-00090 | 2 | 8056|12314 | 8056 | True |  | 60c71fd12907bdd125f131f6a550394c4d299f754d01d49f75cc5e8b338135f8 |
| FIRMS-KAB-00093 | 2 | 1828|3704 | 1828 | True |  | a7f486d5ecff8f564db04271a2c02479ef5859edbeb1d509d627ffe9e1888f83 |

## Configuration Results (36 configs)

| config_id | eps_km | min_samples | temporal_window_hours | temporal_windows_with_observations | temporal_windows_with_clusters | total_clusters | total_clustered_observations | total_noise_observations | pct_observations_clustered | pct_observations_noise | min_cluster_size | median_cluster_size | max_cluster_size |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| eps2km_ms2_win1h | 2 | 2 | 1 | 97 | 97 | 704 | 11903 | 3097 | 79.35 | 20.65 | 2 | 8 | 56 |
| eps2km_ms2_win3h | 2 | 2 | 3 | 33 | 33 | 235 | 11983 | 3017 | 79.89 | 20.11 | 2 | 23 | 147 |
| eps2km_ms2_win6h | 2 | 2 | 6 | 17 | 17 | 118 | 11993 | 3007 | 79.95 | 20.05 | 2 | 44 | 280 |
| eps2km_ms2_win24h | 2 | 2 | 24 | 5 | 5 | 35 | 12002 | 2998 | 80.01 | 19.99 | 2 | 163 | 1068 |
| eps2km_ms3_win1h | 2 | 3 | 1 | 97 | 97 | 677 | 11849 | 3151 | 78.99 | 21.01 | 3 | 8 | 56 |
| eps2km_ms3_win3h | 2 | 3 | 3 | 33 | 33 | 233 | 11979 | 3021 | 79.86 | 20.14 | 3 | 23 | 147 |
| eps2km_ms3_win6h | 2 | 3 | 6 | 17 | 17 | 117 | 11991 | 3009 | 79.94 | 20.06 | 3 | 44 | 280 |
| eps2km_ms3_win24h | 2 | 3 | 24 | 5 | 5 | 30 | 11992 | 3008 | 79.95 | 20.05 | 3 | 166 | 1068 |
| eps2km_ms5_win1h | 2 | 5 | 1 | 97 | 96 | 592 | 11509 | 3491 | 76.73 | 23.27 | 5 | 9 | 56 |
| eps2km_ms5_win3h | 2 | 5 | 3 | 33 | 32 | 232 | 11970 | 3030 | 79.8 | 20.2 | 7 | 23 | 147 |
| eps2km_ms5_win6h | 2 | 5 | 6 | 17 | 16 | 116 | 11987 | 3013 | 79.91 | 20.09 | 20 | 44 | 280 |
| eps2km_ms5_win24h | 2 | 5 | 24 | 5 | 4 | 29 | 11989 | 3011 | 79.93 | 20.07 | 130 | 166 | 1068 |
| eps5km_ms2_win1h | 5 | 2 | 1 | 97 | 97 | 604 | 12004 | 2996 | 80.03 | 19.97 | 2 | 11 | 57 |
| eps5km_ms2_win3h | 5 | 2 | 3 | 33 | 33 | 207 | 12009 | 2991 | 80.06 | 19.94 | 2 | 30 | 147 |
| eps5km_ms2_win6h | 5 | 2 | 6 | 17 | 17 | 110 | 12015 | 2985 | 80.1 | 19.9 | 2 | 51.5 | 282 |
| eps5km_ms2_win24h | 5 | 2 | 24 | 5 | 5 | 60 | 12065 | 2935 | 80.43 | 19.57 | 2 | 2 | 1070 |
| eps5km_ms3_win1h | 5 | 3 | 1 | 97 | 97 | 583 | 11962 | 3038 | 79.75 | 20.25 | 3 | 12 | 57 |
| eps5km_ms3_win3h | 5 | 3 | 3 | 33 | 33 | 201 | 11997 | 3003 | 79.98 | 20.02 | 4 | 33 | 147 |
| eps5km_ms3_win6h | 5 | 3 | 6 | 17 | 17 | 101 | 11997 | 3003 | 79.98 | 20.02 | 4 | 70 | 282 |
| eps5km_ms3_win24h | 5 | 3 | 24 | 5 | 5 | 26 | 11997 | 3003 | 79.98 | 20.02 | 4 | 246 | 1070 |
| eps5km_ms5_win1h | 5 | 5 | 1 | 97 | 96 | 533 | 11782 | 3218 | 78.55 | 21.45 | 5 | 14 | 57 |
| eps5km_ms5_win3h | 5 | 5 | 3 | 33 | 32 | 200 | 11993 | 3007 | 79.95 | 20.05 | 7 | 33 | 147 |
| eps5km_ms5_win6h | 5 | 5 | 6 | 17 | 16 | 100 | 11993 | 3007 | 79.95 | 20.05 | 20 | 71 | 282 |
| eps5km_ms5_win24h | 5 | 5 | 24 | 5 | 4 | 25 | 11993 | 3007 | 79.95 | 20.05 | 130 | 304 | 1070 |
| eps10km_ms2_win1h | 10 | 2 | 1 | 97 | 97 | 604 | 12004 | 2996 | 80.03 | 19.97 | 2 | 11 | 57 |
| eps10km_ms2_win3h | 10 | 2 | 3 | 33 | 33 | 211 | 12017 | 2983 | 80.11 | 19.89 | 2 | 28 | 147 |
| eps10km_ms2_win6h | 10 | 2 | 6 | 17 | 17 | 130 | 12055 | 2945 | 80.37 | 19.63 | 2 | 45 | 282 |
| eps10km_ms2_win24h | 10 | 2 | 24 | 5 | 5 | 149 | 12248 | 2752 | 81.65 | 18.35 | 2 | 2 | 1070 |
| eps10km_ms3_win1h | 10 | 3 | 1 | 97 | 97 | 583 | 11962 | 3038 | 79.75 | 20.25 | 3 | 12 | 57 |
| eps10km_ms3_win3h | 10 | 3 | 3 | 33 | 33 | 201 | 11997 | 3003 | 79.98 | 20.02 | 4 | 33 | 147 |
| eps10km_ms3_win6h | 10 | 3 | 6 | 17 | 17 | 101 | 11997 | 3003 | 79.98 | 20.02 | 4 | 70 | 282 |
| eps10km_ms3_win24h | 10 | 3 | 24 | 5 | 5 | 31 | 12012 | 2988 | 80.08 | 19.92 | 3 | 170 | 1070 |
| eps10km_ms5_win1h | 10 | 5 | 1 | 97 | 96 | 533 | 11782 | 3218 | 78.55 | 21.45 | 5 | 14 | 57 |
| eps10km_ms5_win3h | 10 | 5 | 3 | 33 | 32 | 200 | 11993 | 3007 | 79.95 | 20.05 | 7 | 33 | 147 |
| eps10km_ms5_win6h | 10 | 5 | 6 | 17 | 16 | 100 | 11993 | 3007 | 79.95 | 20.05 | 20 | 71 | 282 |
| eps10km_ms5_win24h | 10 | 5 | 24 | 5 | 4 | 25 | 11993 | 3007 | 79.95 | 20.05 | 130 | 304 | 1070 |

## Sensitivity Analysis

### By eps (km)

| eps_km | mean_clusters | mean_noise_pct | mean_clustered_pct |
| --- | --- | --- | --- |
| 2 | 259.8 | 20.47 | 79.53 |
| 5 | 229.2 | 20.11 | 79.89 |
| 10 | 239 | 19.97 | 80.03 |

### By min_samples

| min_samples | mean_clusters | mean_noise_pct | mean_clustered_pct |
| --- | --- | --- | --- |
| 2 | 263.9 | 19.83 | 80.17 |
| 3 | 240.3 | 20.15 | 79.85 |
| 5 | 223.8 | 20.57 | 79.43 |

### By temporal window (hours)

| temporal_window_hours | mean_clusters | mean_noise_pct | mean_clustered_pct |
| --- | --- | --- | --- |
| 1 | 601.4 | 20.92 | 79.08 |
| 3 | 213.3 | 20.05 | 79.95 |
| 6 | 110.3 | 19.98 | 80.02 |
| 24 | 45.56 | 19.78 | 80.22 |

## Evidence-based observations

- Highest cluster count: `eps2km_ms2_win1h` with 704 clusters.
- Lowest noise percentage: `eps10km_ms2_win24h` with 18.35% noise.
- High cluster count or low noise does not by itself indicate a better operational configuration; it may indicate over-fragmentation or over-merging.
- Largest clusters (99th percentile by observation count): 93 clusters; max size 1070.
- Clusters with outside-reference-bbox observations: 89.
- Clusters with investigation-required observations: 1490.

## Limitations

- Organizer data is simulated/demo; results are not operational wildfire confirmations.
- Confidence is ordinal and not a calibrated probability.
- Negative FRP sentinels (-999) and missing FRP are not imputed; FRP statistics use only legitimate positive FRP values.
- Approximate Algeria reference bbox is a sanity check, not an official boundary; out-of-bbox observations are retained and flagged.
- Fixed temporal windows can split detections near boundaries; no cross-window merging is performed.
- DBSCAN labels are local to window/config; experiment-specific cluster IDs are provided for traceability.

## Recommendations for next milestone

- Review stable mid-range configurations (e.g., compare eps=5km/min_samples=3 across windows) against over-fragmented and over-merged extremes.
- Before selecting parameters, inspect cluster spatial footprints and boundary-split cases.
- Do not select a configuration solely by cluster count or noise percentage.
- Carry investigation flags, duplicate traceability, and unknown FRP/confidence into Phase 3 temporal persistence analysis.
