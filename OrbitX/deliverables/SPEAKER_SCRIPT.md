# VIGIFEU DZ — Speaker Script (Detailed)

## Format
- **Default duration:** 12 minutes (can compress to 10, expand to 15).
- **Deck:** `VIGIFEU_DZ_Demo.pptx` / `VIGIFEU_DZ_Demo.pdf` (19 slides: 15 main + 4 appendix).
- **Scenario:** `P01-TEMP-00006` El Kala, scenario timestamp `2026-11-27T10:00:00Z`.
- **Source of truth:** verified engine outputs in `deliverables/assets/generated/facts.json` and code/config. No UI screenshots (frontend is being redesigned).

## Recommended timing
| Segment | Slides | Time | Cumulative |
|---|---:|---:|---:|
| Hook + problem | 1-2 | 1:30 | 1:30 |
| Architecture | 3 | 1:00 | 2:30 |
| P01 evidence | 4-5 | 2:00 | 4:30 |
| P02 + P03 | 6-7 | 2:00 | 6:30 |
| Drone rationale + P04 | 8-9 | 2:00 | 8:30 |
| P05 + P06 | 10-11 | 1:30 | 10:00 |
| End-to-end + honesty + close | 12-15 | 2:00 | 12:00 |
| Buffer / Q&A bridge | appendix | 0:00-3:00 | 12:00-15:00 |

---

## Slide 1 — Cover (0:00-0:30)
**Goal:** Set identity and boundary.
**Say:** "VIGIFEU DZ is an evidence-first wildfire intelligence prototype. The problem is not just detecting a hot pixel — it is deciding what it means, who is threatened, and whether a reconnaissance UAV can safely look. This is a scenario replay built from verified engine outputs, not a live operational system and not a flight authorization."
**Show:** Title, module chain.
**Action:** Pause on the chain: P01→P06.
**Caveat:** No live feed, no real dispatch.
**Fallback:** If asked about UI immediately: "The frontend is being redesigned; this deck uses the verified engine/document outputs."

## Slide 2 — The problem (0:30-1:30)
**Goal:** Explain why the chain is fragmented.
**Say:** "A thermal anomaly is a pixel, not a confirmed fire. Operators need five decisions: detect, investigate, forecast, alert, and task. Today those decisions are often disconnected. P01 gives us 15,000 thermal observations, which become 7 candidate events with 4 hypotheses each. The point is not to automate a conclusion; it's to carry evidence and uncertainty forward."
**Show:** 5-step chain and operator questions.
**Action:** Point to "candidate, scenario, horizon" as uncertainty labels.
**Caveat:** 15k/7/4 are P01 pipeline outputs, not performance claims.

## Slide 3 — Architecture (1:30-2:30)
**Goal:** Give the honest system map.
**Say:** "The architecture has six modules. P01 clusters and explains. P02 projects spread. P03 emits auditable alerts. P04 checks UAV feasibility. P05 plans coverage. P06 monitors changes and applies hard safety invariants. The engines are implemented and tested — 232 tests pass. P04/P05/P06 have real API endpoints. P01/P02/P03 routes are contract-shaped mocks, so the live wiring is the next step. That's why this deck uses engine outputs, not the current UI."
**Show:** Module row and status table.
**Action:** Emphasize "implemented" vs "wired."
**Caveat:** 232 passed; ERA5 suite blocked by missing xarray (do not claim full suite).

## Slide 4 — P01 clustering (2:30-3:30)
**Goal:** Explain how detections become candidate events.
**Say:** "P01 normalizes FIRMS observations, runs Haversine DBSCAN with eps 5 kilometers, min_samples 3, and a 6-hour window. It then links clusters temporally: 48-hour max gap, 15 km centroid distance, 8 km footprint gap, 12-hour confirmed gap, 1 km² expansion tolerance. The result is 7 temporal events, 11,997 assigned observations, and 3,003 noise observations. Noise is kept — not discarded — because absence of cluster membership is also evidence."
**Show:** Pipeline and parameter table.
**Action:** Read the three key params: 5 km / 3 / 6 h.
**Caveat:** Not a supervised fire classifier; no labeled ground truth.

## Slide 5 — P01 evidence (3:30-4:30)
**Goal:** Make the evidence ledger concrete.
**Say:** "Take event P01-TEMP-00006 near El Kala. It has 2,800 observations across 12 temporal nodes. The four hypotheses are scored as heuristic evidence points, not probabilities. Wildfire is supported at 39.5. Agricultural and industrial are weak at 25.5. Isolated anomaly is contradicted at 0.0. The priority is 22.61, LOW — and that means low information priority for human review, not low danger. The event is near forest features and settlements, so P02 and P03 must evaluate threat."
**Show:** Hypothesis chart and context cards.
**Action:** Point to "score is not probability" and "priority is not severity."
**Caveat:** Missing context lowers information priority; it does not clear the event.

## Slide 6 — P02 spread (4:30-5:30)
**Goal:** Show a defensible forecast scenario.
**Say:** "P02 uses the matched wind/terrain record WIND-49: 37.4 km/h wind from 227 degrees, slope 16.4 degrees, dryness 0.95. The spread rate is a simple illustrative model: 0.10 plus 0.015 times wind, plus 0.005 times slope, plus 0.25 times dryness — capped at 5 km/h. That gives 0.9805 km/h. We generate 1, 3, and 6-hour footprints: 2.29, 12.83, and 44.48 square kilometers. All intersect geofence GF-03, El Kala Biosphere. The ETI is the bounded interval zero to one hour — a coarse horizon, not an exact arrival time."
**Show:** Forecast map.
**Action:** Trace the 1h/3h/6h ellipses into GF-03.
**Caveat:** Coefficients provisional; not calibrated.

## Slide 7 — P03 alerts (5:30-6:30)
**Goal:** Show auditable, deduped alerting.
**Say:** "P03 turns state changes into alerts. Five triggers: NEW, ESCALATION, EXPANSION, THREAT, URGENT. The prototype thresholds are FRP plus 25 percent, footprint plus 20 percent, and urgent ETI at or below one hour. For this event, the first update emits NEW HIGH, THREAT HIGH for GF-03, and URGENT CRITICAL because the ETI upper bound is one hour. If a prior state existed, the same engine also emits escalation and expansion alerts. Every alert carries trigger, evidence, prior state, and a SHA-256 fingerprint so the same condition does not create an alert storm."
**Show:** Trigger table and alert cards.
**Action:** Read one evidence line.
**Caveat:** Thresholds prototype; severity input HIGH is a demo input because GF-03 is high-priority; P01 priority remains LOW.

## Slide 8 — Why dispatch a drone (6:30-7:15)
**Goal:** Separate operational need from technical feasibility.
**Say:** "A satellite pixel is not ground truth. A reconnaissance drone can confirm smoke or flame, observe local wind and spot fires, and verify the geofence threat. But the operational need to look is different from the technical ability to fly. P04 answers only the technical question: can this specific UAV profile reach the target and return within wind, energy, and reserve constraints? It does not authorize flight. There is no autonomous real-world dispatch."
**Show:** Left/right split.
**Action:** Say the line: "eyes, not authority."
**Caveat:** Depot availability unknown; not authorized for real flight.

## Slide 9 — P04 feasibility (7:15-8:30)
**Goal:** Prove the safety gate.
**Say:** "P04 uses the Atlas-Recon-X1 profile: 55 minutes endurance, 65 km/h cruise, 450-meter swath, 42 km/h max safe wind, 20 percent reserve. For El Kala, El Tarf depot is 8.24 km away. Wind gives a tailwind outbound and a headwind back: 4.95 minutes out, 12 minutes inspection, 16.41 minutes return. Total 33.36 minutes, 60.66 percent energy, 39.34 percent reserve remaining. Decision: GO. Tizi Ouzou is 387.97 km away and fails badly: 879 minutes and negative reserve — NO_GO. This is a certificate, not a launch command. Also note the crosswind assumption discrepancy: backend 20, frontend 30, PRD not specified."
**Show:** Depot table and wind triangle.
**Action:** Point at the NO_GO negative reserve.
**Caveat:** Crosswind limit is an unresolved assumption.

## Slide 10 — P05 coverage (8:30-9:15)
**Goal:** Show planning and the P04/P05 integration caveat.
**Say:** "If El Tarf is GO, P05 plans the scan. Spacing is swath times one minus overlap: 450 meters times 0.8 gives 360 meters. For the 8.23 square kilometer target, the boustrophedon route is 22.84 km, 21.08 minutes, 100 percent polygon coverage. But P05 computes geometry, not endurance. When we pass the 21.08-minute scan into P04, the mission is still GO with 22.83 percent reserve. If the target grows to 9.42 square kilometers, scan time becomes 25.20 minutes and reserve drops to 15.34 percent — NO_GO. That is why P04 must consume P05 scan time."
**Show:** Route map and sensitivity table.
**Action:** Emphasize 360 m and the 20% reserve boundary.
**Caveat:** 100% is polygon coverage, not terrain/no-fly/obstacle coverage.

## Slide 11 — P06 autopilot (9:15-10:00)
**Goal:** Show conservative adaptation.
**Say:** "Missions change. P06 watches wind, battery, target movement, and phase. Thresholds: 8 km/h wind change, 25 percent battery, 0.5 km target movement. In the event, wind rises from 37.4 to 45.5 km/h and the target moves 0.67 km. P06 requests P04 reassessment. P04 returns CONDITIONAL because the target is just outside the wind grid coverage. The decision is RETURN_TO_BASE. That is the right failure mode: missing safety evidence is not treated as safe."
**Show:** State machine and actual event card.
**Action:** Point to "hard safety invariants cannot be overridden."
**Caveat:** Wind-grid edge is a known limitation; fix by extending grid.

## Slide 12 — End-to-end demo (10:00-10:45)
**Goal:** Tie the whole chain together.
**Say:** "One incident, six decisions. P01 flags a candidate event. P02 shows GF-03 threatened within the first hour. P03 emits NEW, THREAT, URGENT. P04 finds El Tarf feasible. P05 plans a 360-meter sweep. P06 returns to base when wind and target change create uncertainty. The chain is the product: evidence, forecast, alert, safe tasking, adaptation."
**Show:** Timeline.
**Action:** Use the 0:00–9:30 timing tags as the demo path.
**Caveat:** Conceptual demo path; UI is being redesigned.

## Slide 13 — Real vs simulated (10:45-11:15)
**Goal:** Preempt credibility attacks.
**Say:** "We are explicit about what is real. Implemented and tested: the engines and 232 tests. Implemented but not wired: P01/P02/P03 routes are mocks and the frontend is scenario replay. Simulated: organizer data and provisional coefficients. Not specified: certified crosswind, calibration, live feed, field validation, and real authorization. The PRD PDF was absent, so PRD-specific values are marked as requiring confirmation."
**Show:** Four columns.
**Action:** Read the red "What we do not claim" line.

## Slide 14 — Limitations (11:15-11:40)
**Goal:** Show maturity.
**Say:** "The main limitations are clear: coarse wind grid, uncalibrated spread, false positives, incomplete P05/P04 integration, no live feed, and no flight authorization. Each has a mitigation or a stop condition. The operational boundary is simple: the system recommends; a human decides."
**Show:** Limitation cards.
**Action:** Highlight the wind-grid/El Kala edge case as a real example.

## Slide 15 — Conclusion (11:40-12:00)
**Goal:** Close with a defensible claim.
**Say:** "VIGIFEU DZ proves the chain. It is traceable, auditable, and safety-gated. The next step is a supervised pilot: wire the routes, extend the wind grid, calibrate on historical fires, integrate scan energy into mission feasibility, and work with authorities. Ready for a supervised pilot — not autonomous operations."
**Show:** Proof points and roadmap.
**Action:** Stop on the final line.

---

## Appendix use (12:00-15:00)
- **A (Formulas):** use when asked for math.
- **B (Data):** use when asked about provenance/simulation.
- **C (Verification):** use when asked "is this tested?"
- **D (Q&A):** quick cue cards; full answers in `JURY_QA.md`.

## Fallback plan
- If projector/resolution fails: use PDF.
- If PPT animations/fonts look off: use PDF.
- If asked for live UI: explain frontend is being redesigned; show generated maps and `facts.json` outputs.
- If asked for a number not in fact table: say "Not specified / requires confirmation."
- If challenged on autonomy: repeat "recommendation only, human review required, not flight authorization."
