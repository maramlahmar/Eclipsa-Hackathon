# Phase 5 Explainable Scoring and Event Prioritization

## Run summary

- Events processed: 7.
- Event/hypothesis assessments: 28 (four independent assessments per event).
- Contribution ledger rows, including missing evidence: 247.
- Event observations retained with full detection/source/duplicate traceability: 11997.
- Unassigned Phase 4 noise observations preserved: 3003.
- Original Phase 1–4 inputs matched their before-run SHA-256 snapshots: True.

Scores are experimental heuristic evidence points. They are not probabilities, calibrated confidence, wildfire predictions, or fire-risk estimates. An investigation-priority score is for human review and is not fire severity.

## Scoring formula

Each evidence row gets a configured base weight multiplied by its configured source-reliability factor and a bounded measurement multiplier. Supporting contributions are positive; contradicting contributions are reported separately as positive magnitudes and reduce the net score. Missing evidence contributes zero points and is represented in completeness and uncertainty instead.
Evidence rows are grouped by event, hypothesis, evidence family, and direction. Within each family, contributions are proportionally scaled if their sum exceeds that family cap; every single row is capped before grouping. This limits correlated FRP/persistence, repeated nearby features, and repeated quality flags from dominating a result.
`support_score_0_100` is the capped sum of supporting contributions. `contradicting_contribution_0_100` is the capped magnitude opposing the hypothesis. `net_heuristic_score_0_100 = max(0, support - contradiction)`. The family weights, reliability values, score thresholds, and priority thresholds are listed in `phase5_scoring_rules.json`.
Evidence completeness is the mean of five information domains: thermal measurement coverage, temporal-window coverage, quality review availability, hypothesis-specific mapped/context evidence availability, and independent validation availability. It is descriptive and is not subtracted from the score. Missing map matches remain unknown.
Evidence quality is the contribution-weighted mean of configured source reliability values. The uncertainty index combines unobserved information domains with support/contradiction balance. These are heuristic diagnostics, not calibrated uncertainty probabilities.

## Event scores and priority

| Event | H1 score/status | H2 score/status | H3 score/status | H4 score/status | Investigation priority |
|---|---|---|---|---|---|
| P01-TEMP-00001 | 39.5 / SUPPORTED_BY_EVIDENCE | 35.5 / WEAK_EVIDENCE | 33.2 / WEAK_EVIDENCE | 2.5 / CONFLICTING_EVIDENCE | 75.0 / HIGH_PRIORITY |
| P01-TEMP-00002 | 18.0 / WEAK_EVIDENCE | 18.0 / WEAK_EVIDENCE | 18.0 / WEAK_EVIDENCE | 0.0 / CONTRADICTED_BY_EVIDENCE | 15.0 / LOW_PRIORITY |
| P01-TEMP-00003 | 32.0 / WEAK_EVIDENCE | 18.0 / WEAK_EVIDENCE | 28.0 / WEAK_EVIDENCE | 0.0 / CONTRADICTED_BY_EVIDENCE | 5.0 / LOW_PRIORITY |
| P01-TEMP-00004 | 18.0 / WEAK_EVIDENCE | 18.0 / WEAK_EVIDENCE | 28.0 / WEAK_EVIDENCE | 0.0 / CONTRADICTED_BY_EVIDENCE | 10.0 / LOW_PRIORITY |
| P01-TEMP-00005 | 32.0 / WEAK_EVIDENCE | 25.7 / WEAK_EVIDENCE | 28.0 / WEAK_EVIDENCE | 0.0 / CONTRADICTED_BY_EVIDENCE | 0.0 / LOW_PRIORITY |
| P01-TEMP-00006 | 39.5 / SUPPORTED_BY_EVIDENCE | 25.5 / WEAK_EVIDENCE | 25.5 / WEAK_EVIDENCE | 0.0 / CONTRADICTED_BY_EVIDENCE | 22.61 / LOW_PRIORITY |
| P01-TEMP-00007 | 35.0 / WEAK_EVIDENCE | 28.7 / WEAK_EVIDENCE | 21.0 / WEAK_EVIDENCE | 0.0 / CONTRADICTED_BY_EVIDENCE | 10.87 / LOW_PRIORITY |

Priority is composed from normalized data-quality burden (maximum component 30), event-specific missing mapped-context information (15), conflicting evidence (30), footprint expansion (15), uncertain associations (10), and conditional FRP context (5). The FRP component is enabled only alongside a separate quality or expansion indicator. Thresholds are demonstrator defaults, not empirically calibrated.

## Data and integrity

Input integrity verification: **True**. The runner hashes normalized observations, Phase 2 assignments/cluster outputs, Phase 3 event/node/association/membership/noise outputs, Phase 4 assessments/evidence/context/noise outputs, reports/configuration, and relevant P01 implementation files before and after the run. See `phase5_input_integrity.json`.
Phase 4 assessment rows and evidence were consumed directly. Phase 3 event durations, windows, association certainty, footprint trends, and member observations supplied additional temporal/traceability metrics. Phase 1 normalized records were cross-checked by `(detection_id, source_row_number)`. Confidence remains ordinal and is not interpreted as probability.
All 3,003 noise observations remain in `unassigned_noise_observations.csv`; they are not attached to Phase 3 events. Event-member observations are preserved in `event_observation_traceability.csv`, including quality flags and duplicate source-row metadata. Duplicate payloads remain one canonical event observation and are not double-weighted.
Geofabrik/EONET context reliability inherits Phase 4 limitations: OSM feature presence is contextual, missing mapped features are unknown, and EONET-like entries are curated/simulated rather than live or independent. No unsupported spatial absence was used as contradictory evidence.

## Actual priority categories

| Category | Event count |
|---|---:|
| HIGH_PRIORITY | 1 |
| MEDIUM_PRIORITY | 0 |
| LOW_PRIORITY | 6 |
| INSUFFICIENT_INFORMATION | 0 |

## Limitations and integration

- Weights and reliability multipliers are transparent demonstrator choices; no calibration dataset or expert-elicited validation set was available.
- The seven-event organizer dataset is simulated/demo data; results should not be operationalized.
- Evidence families reduce double counting but cannot remove all dependence among upstream measurements.
- A numerical score does not select a winning hypothesis. Multiple hypotheses may remain supported, weak, conflicting, contradicted, or insufficient.
- Priority categories identify human-review order only and must not be presented as incident severity, fire spread risk, or confirmed wildfire status.
- P02/P03 consumers should use scores with the evidence IDs, rule IDs, completeness, and limitations; do not treat the score as a probability.

## Outputs

- `event_hypothesis_scores.csv` — one hypothesis assessment per event with support, contradiction, net points, completeness, quality, uncertainty, and the Phase 4 status.
- `event_investigation_priorities.csv` — seven separate human-review priority assessments and component explanations.
- `evidence_contribution_ledger.csv` — rule-level traceability and capped numerical contributions.
- `event_scoring_context.csv` — temporal, FRP, quality, duplicate, and footprint summary measures used by Phase 5.
- `event_observation_traceability.csv` and `unassigned_noise_observations.csv` — preserved observations and source/duplicate links.
- `phase5_scoring_rules.json` and `phase5_input_integrity.json`.
- `phase5_hypothesis_score_matrix.svg` and `phase5_priority_components.svg`.
- `PHASE5_EXPLAINABLE_SCORING_REPORT.md`.
