# VIGIFEU DZ — Fact / Verification Table

Purpose: every number or claim used in the demo deck is either verified against code/data output or explicitly marked as an assumption / not specified. The deck is **engine/document based** (no current UI screenshots) because the frontend is being redesigned.

## Source-of-truth rule
- **Verified** = found in code, config, generated output, or a reproducible command in this repo.
- **Assumption** = implemented/defaulted in code but not certified by a PRD or field evidence.
- **Simulated** = organizer/demo data or scenario value, not live/real-world observation.
- **NOT SPECIFIED / REQUIRES CONFIRMATION** = requested by deck/jury but not present in code and PRD PDF absent.

## Global context
| Item | Value | Source | Status |
|---|---|---|---|
| PRD `toFigma.pdf` | Not present in workspace | workspace search / file check | NOT SPECIFIED / REQUIRES CONFIRMATION |
| UI screenshots | Not used in deck | user instruction: frontend will change | Intentional |
| Frontend role | Scenario replay / prototype UI | `OrbitX/frontend/src/features/*`, app routes | Verified |
| P01/P02/P03 API routes | Contract-shaped mocks | `OrbitX/backend/app/routers/p1.py`, `p2.py`, `p3.py` | Verified |
| P04/P05/P06 API routes | Real service endpoints | `OrbitX/backend/app/routers/p4.py`, `p5.py`, `p6.py` | Verified |
| Test result | 232 passed; ERA5 suite blocked by missing `xarray` | `python -m pytest` run (backend+fire+eonet+weather+geofabrik) | Verified |
| Test count breakdown | 70 backend + 79 fire + 30 EONET + 25 weather + 28 Geofabrik | pytest output | Verified |

## P01 — FireFingerprint (actual outputs)
| Item | Value | Source | Status |
|---|---|---|---|
| Demo event | `P01-TEMP-00006` (El Kala) | `data/03_MODULE_DATA/P01_FIREFINGERPRINT/experiments/PHASE3_TEMPORAL_PERSISTENCE/temporal_event_summaries.csv` | Verified |
| Centroid | 36.7947376, 8.3997176 | computed from `temporal_cluster_nodes.csv` (observation-weighted) | Verified |
| Observations / nodes | 2,800 observations, 12 cluster nodes | `temporal_event_summaries.csv` / `event_context_summary.csv` | Verified |
| Distinct UTC dates | 3 | `event_context_summary.csv` | Verified |
| Missing/negative FRP | 0 missing, 0 negative | `event_context_summary.csv` | Verified |
| Footprint dynamics | 5 expansion, 3 contraction, 3 stable windows | `event_context_summary.csv` | Verified |
| Forest context | 3 nearby forest features; nearest 0.0 km | `event_context_summary.csv` | Verified |
| Settlements | 3 nearby mapped settlements | `event_context_summary.csv` | Verified |
| H1 Wildfire | 39.5, SUPPORTED_BY_EVIDENCE | `event_hypothesis_scores.csv` | Verified |
| H2 Agricultural burning | 25.5, WEAK_EVIDENCE | `event_hypothesis_scores.csv` | Verified |
| H3 Industrial heat | 25.5, WEAK_EVIDENCE | `event_hypothesis_scores.csv` | Verified |
| H4 Isolated anomaly | 0.0, CONTRADICTED_BY_EVIDENCE | `event_hypothesis_scores.csv` | Verified |
| Priority | 22.61, LOW_PRIORITY | `event_investigation_priorities.csv` | Verified |
| Priority meaning | Information priority for human review, not fire severity | P01 scoring logic / deck wording | Verified interpretation |
| DBSCAN config | eps 5 km, min_samples 3, 6h window | P01 config/experiment artifacts | Verified |
| Temporal association | max gap 48h, centroid 15km, footprint gap 8km, confirmed gap 12h, expansion tolerance 1 km² | P01 config/experiment artifacts | Verified |
| Pipeline totals | 15,000 canonical; 11,997 assigned; 3,003 noise; 7 events; 28 assessments; 247 ledger rows | P01 outputs/summary | Verified |

## P02 — FireFuture (actual engine run for event 6)
| Item | Value | Source | Status |
|---|---|---|---|
| Scenario timestamp | 2026-11-27T10:00:00Z | `deliverables/prepare_assets.py` run / P02 match | Simulated scenario timestamp |
| Matched wind record | WIND-49, 37.4 km/h, from 227° | `wind_terrain_grid_normalized.csv` via `match_weather` | Verified |
| Terrain/slope/dryness | slope 16.4°, fuel dryness 0.95 | wind grid / P02 weather result | Verified |
| Spread rate | 0.9805 km/h | P02 output (`rate_components_kmh` total) | Verified |
| Formula | `rate = 0.10 + 0.015*wind + 0.005*slope + 0.25*dryness`, cap 5.0 km/h | `backend/earth_intelligence/prediction/spread.py` | Verified |
| Initial radius / crosswind ratio | 250 m / 0.35 | `spread.py` defaults | Verified (provisional) |
| 1/3/6h areas | 2.2926 / 12.8267 / 44.4814 km² | P02 output | Verified |
| Geofence intersection | GF-03 intersects at 1h, 3h, 6h | P02 geofence output | Verified |
| ETI | bounded interval (0,1] h, method first_intersecting_discrete_forecast_horizon | P02 ETI output | Verified |
| Model status | Illustrative, not calibrated | `spread.py` / docs | Verified limitation |

## P03 — AlertBrain (actual engine run)
| Item | Value | Source | Status |
|---|---|---|---|
| Triggers | NEW, ESCALATION, EXPANSION, THREAT, URGENT | `backend/adaptive_response/alert_engine.py` | Verified |
| Thresholds | FRP +25%, footprint +20%, urgent ETI ≤ 1h | `alert_engine.py` / README | Verified (prototype) |
| First update (event 6) | NEW HIGH; THREAT HIGH (GF-03); URGENT CRITICAL (ETI 0-1h) | P03 output | Verified |
| Change update example | ESCALATION HIGH, ESCALATION HIGH (FRP), EXPANSION HIGH, THREAT HIGH, URGENT CRITICAL | P03 output with illustrative prior state | Verified given demo prior state |
| Demo prior state | severity MEDIUM, FRP 40.0 MW, footprint 10.0 km², no threatened zones | `prepare_assets.py` | Simulated/illustrative |
| Severity input for first state | HIGH (demo input because GF-03 is HIGH priority geofence) | `prepare_assets.py` | Simulated/explicit choice |
| Dedupe | SHA-256 fingerprint excludes IDs/timestamps; SQLite state | `alert_engine.py` / `state_store.py` | Verified |

## P04 — DroneGuardian (actual engine run)
| Item | Value | Source | Status |
|---|---|---|---|
| UAV profile | Atlas-Recon-X1, 55 min, 65 km/h, 450 m swath, 42 km/h max wind, 20% reserve | `uav_depots_normalized.json` / P04 certificate | Verified |
| Crosswind assumption | 20 km/h backend default; frontend slider 30 km/h; PRD no certified limit | `feasibility.py`, `MissionsPage.tsx` | Verified discrepancy / assumption |
| Depot Tarf | 8.242 km, out 4.951 min, inspect 12 min, return 16.410 min, total 33.361 min, 60.656% energy, 39.344% remaining, GO | P04 output | Verified |
| Depot Tizi | 387.965 km, total 879.686 min, 1599.428% energy, -1499.428% remaining, NO_GO | P04 output | Verified |
| Tarf wind components | outbound tailwind 34.877 km/h, crosswind 13.503 km/h; return headwind 34.865 km/h, crosswind 13.534 km/h | P04 output | Verified |
| Human review | Required; not flight authorization; depots not authorized for real flight | P04 certificate | Verified |
| P04 with P05 scan (21.083 min) | total 42.444 min, remaining 22.829%, GO | P04 output (inspection=scan time) | Verified |

## P05 — SmartSweep (actual engine run)
| Item | Value | Source | Status |
|---|---|---|---|
| Spacing formula | `S = W(1-o) = 450*(1-0.2)=360 m` | `coverage_planner.py` / P05 output | Verified |
| Base case target | 8.234495 km² (event-centered polygon) | P05 output | Verified scenario geometry |
| Base case result | 100% coverage, 22.840 km route, 21.083 min, 360 m spacing | P05 output | Verified |
| Large case | 9.422163 km², 100% coverage, 25.201 min | P05 output | Verified |
| Large case P04 impact | total 46.562 min, remaining 15.342%, NO_GO | P04 output | Verified |
| Limitation | P05 computes geometry/time; does not enforce endurance | `coverage_planner.py` behavior | Verified |

## P06 — Mission Autopilot (actual engine run)
| Item | Value | Source | Status |
|---|---|---|---|
| Thresholds | wind change 8 km/h, battery critical 25%, target move 0.5 km | `mission_autopilot.py` / README | Verified |
| Actual event | wind 37.4→45.5 (+8.1, critical), target moved 0.672 km, battery 78→66% | P06 output | Verified |
| Decision | RETURN_TO_BASE | P06 output | Verified |
| P4 reassessment | CONDITIONAL (wind grid does not cover target) | P06 output / P04 behavior | Verified |
| Explanation | "Wind changed by 8.1 km/h"; "Target moved by 0.67 km"; "Wind coverage unavailable at the target (out_of_coverage). Re-planning is blocked..." | P06 output | Verified |

## Wind grid / data provenance
| Item | Value | Source | Status |
|---|---|---|---|
| Wind grid | 6,000 rows, 121 timestamps, 50 nodes, lat 31.0–36.6, lon -1.0–8.9 | `wind_terrain_grid_normalized.csv` | Verified |
| Grid caveat | El Kala (36.79N) is outside northern edge (36.6N) → P04 strict bbox can return out_of_coverage | wind grid + P04 code behavior | Verified |
| Geofences | GF-01 Yakouren, GF-02 Azazga, GF-03 El Kala, GF-04 Ouarsenis | `geofences_normalized.geojson` | Verified |
| Depots | DEPOT-TIZI, DEPOT-TARF; `not_authorized_for_real_flight` | `uav_depots_normalized.json` | Verified |

## Items to say out loud as NOT SPECIFIED
- Certified crosswind limit (backend 20 vs frontend 30; PRD absent).
- P02 calibration/accuracy against observed fires.
- Live data feed latency / operational readiness.
- Real airspace/authority integration and flight authorization.
- Field validation / confusion matrix / detection accuracy (no ground-truth claim).
- Any PRD-specific requirement not present in code.
