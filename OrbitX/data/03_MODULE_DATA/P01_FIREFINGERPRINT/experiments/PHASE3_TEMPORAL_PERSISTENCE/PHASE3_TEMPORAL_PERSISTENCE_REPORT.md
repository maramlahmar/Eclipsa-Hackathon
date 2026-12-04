# Phase 3 Temporal Persistence Analysis

## Run summary

- Existing DBSCAN configuration: `eps5km_ms3_win6h` (no reclustering performed).
- Cluster nodes: 101; explicit candidate associations: 94; event components: 7.
- Associations: 78 confirmed observation continuity, 16 uncertain association.
- Member observations with source-row/duplicate traceability: 11997.
- DBSCAN noise observations retained: 3003.
- DBSCAN-excluded observations retained: 0.
- UTC temporal bins represented: 17; zero-observation bins marked as gaps: 0.
- Split candidate nodes observed: 0; merge candidate nodes observed: 0. Detection logic is covered by synthetic tests.
- Phase 2 normalized dataset, assignment output, cluster summary, metadata, and Phase 1/2 source files match the recorded Phase 2 close-out digests: True. See `phase3_input_integrity.json`.

## Method

DBSCAN cluster IDs are treated as window-local references. Distinct cluster nodes are connected only between successive occupied UTC bins when the observation-time gap is within the configured maximum, centroid Haversine distance is within its limit, and estimated edge-to-edge footprint gap is within its limit. Footprint radius uses the existing cluster maximum distance from centroid. Candidate links form event components; split and merge indications come from multiple outgoing/incoming links.

A link is labeled `confirmed_observation_continuity` only when the observation gap and footprint gap meet the stricter thresholds and neither cluster contains `investigation_required` observations. This wording describes observation continuity only. Other accepted links are `uncertain_association`. A missing later observation is reported as not reobserved in the available horizon; it is never interpreted as extinction.

Footprint expansion/contraction compares an approximate local rectangular area from cluster bounding boxes and is descriptive only. All source detection IDs, canonical source rows, all duplicate source rows, duplicate group metadata, quality flags, and investigation status remain in the member/noise/excluded records. Noise is retained without event attribution.

## Limitations

Association thresholds are configurable and are a reviewable MVP baseline, not calibrated operational thresholds. DBSCAN summarizes observations inside fixed windows, so associations can miss within-window evolution or be sensitive to the selected Phase 2 configuration. Connected components can combine chains of uncertain links; inspect edge-level certainty before downstream use. Thermal persistence is not confirmed wildfire activity, and gaps do not establish fire extinction. Geographic area is approximate and may be distorted by longitude wrap or broad extents.

## Outputs

- `temporal_cluster_nodes.csv`
- `temporal_associations.csv`
- `temporal_event_summaries.csv`
- `temporal_event_windows.csv`
- `temporal_observation_membership.csv`
- `temporal_noise_observations.csv`
- `temporal_excluded_observations.csv`
- `temporal_window_summaries.csv`
- `temporal_persistence_config.json`
- `phase3_input_integrity.json`
- `temporal_persistence_timeline.svg`
- `PHASE3_TEMPORAL_PERSISTENCE_REPORT.md`
