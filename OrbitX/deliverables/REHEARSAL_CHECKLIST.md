# VIGIFEU DZ — Rehearsal Checklist & Demo Timing

## Recommended demo timing (12-minute version)
| Time | Duration | Slide(s) | Presenter focus |
|---:|---:|---:|---|
| 0:00 | 0:30 | 1 | Identity + boundary: scenario replay, not live ops. |
| 0:30 | 1:00 | 2 | Problem: pixel ≠ fire; 5 decisions. |
| 1:30 | 1:00 | 3 | Architecture + honest status (232 tests, mock routes). |
| 2:30 | 1:00 | 4 | P01 params: 5 km / 3 / 6 h; 15k→7 events. |
| 3:30 | 1:00 | 5 | P01 evidence: 39.5 not probability; priority not severity. |
| 4:30 | 1:00 | 6 | P02: WIND-49, 0.9805 km/h, GF-03, ETI (0,1]. |
| 5:30 | 1:00 | 7 | P03: NEW/THREAT/URGENT + dedupe. |
| 6:30 | 0:45 | 8 | Drone = eyes, not authority; no autonomous dispatch. |
| 7:15 | 1:15 | 9 | P04: El Tarf GO, Tizi NO_GO, crosswind assumption. |
| 8:30 | 0:45 | 10 | P05: 360 m spacing; scan time affects P04 reserve. |
| 9:15 | 0:45 | 11 | P06: RETURN_TO_BASE on wind+target+coverage uncertainty. |
| 10:00 | 0:45 | 12 | End-to-end chain recap. |
| 10:45 | 0:30 | 13 | Real vs simulated vs not specified. |
| 11:15 | 0:25 | 14 | Limitations + operational boundary. |
| 11:40 | 0:20 | 15 | Close: supervised pilot, not autonomous ops. |
| 12:00 | 3:00 | Appendix | Q&A buffer (formulas/data/tests/quick answers). |

**10-minute cut:** merge Slides 2+3 (1:15), 4+5 (1:30), 8+9 (1:30), 13+14 (0:45).  
**15-minute version:** add 30s each on P01, P02, P04, P06 and 1 min Q&A buffer.

## Pre-demo checklist (T-60 to T-10 min)
- [ ] Open `deliverables/VIGIFEU_DZ_Demo.pdf` (primary) and `VIGIFEU_DZ_Demo.pptx` (backup/editable).
- [ ] Confirm projector aspect ratio is 16:9; check Slides 1, 6, 10 for readability.
- [ ] Disable notifications (Windows Focus Assist / Do Not Disturb).
- [ ] Open `deliverables/FACT_TABLE.md` and `deliverables/JURY_QA.md` on presenter laptop for reference.
- [ ] Have `deliverables/assets/generated/facts.json` available as proof of engine outputs.
- [ ] If demoing code live (optional): terminal ready in `OrbitX/`, Python env active.
- [ ] Water / timer / clicker ready.
- [ ] Confirm the speaking order: who handles P01/P02/P03 and who handles P04/P05/P06 (if team).

## Technical fallback checklist
- [ ] **PDF fallback:** use if fonts/layout differ on venue machine.
- [ ] **No UI demo:** frontend is being redesigned; do not rely on screenshots or live UI clicks.
- [ ] **No internet required:** all maps/figures are local generated assets.
- [ ] **If asked for live proof:** run `python deliverables/prepare_assets.py` to regenerate facts/figures from engines.
- [ ] **If asked for tests:** show pytest result summary (232 passed; ERA5 blocked by missing xarray).
- [ ] **If asked for PRD:** state `toFigma.pdf` was not in workspace; PRD-specific values marked NOT SPECIFIED / REQUIRES CONFIRMATION.

## Slide-by-slide rehearsal checks
- [ ] Slide 1: say "scenario replay, not live ops, not flight authorization."
- [ ] Slide 2: say "pixel ≠ fire."
- [ ] Slide 3: mention 232 tests and mock P01/P02/P03 routes.
- [ ] Slide 4: say 5 km / 3 / 6h.
- [ ] Slide 5: say "39.5 is heuristic evidence points, not probability"; "priority is not severity."
- [ ] Slide 6: say 0.9805 km/h, 2.29/12.83/44.48 km², ETI (0,1].
- [ ] Slide 7: say trigger + evidence + prior state + dedupe.
- [ ] Slide 8: say "eyes, not authority" and "no autonomous dispatch."
- [ ] Slide 9: say 33.36 min, 39.34% reserve, GO; Tizi NO_GO; crosswind assumption.
- [ ] Slide 10: say 360 m spacing; 9.42 km² becomes NO_GO.
- [ ] Slide 11: say RETURN_TO_BASE because wind coverage unavailable / safety cannot be confirmed.
- [ ] Slide 12: 6 decisions, one incident.
- [ ] Slide 13: read "what we do not claim."
- [ ] Slide 14: mention wind-grid edge case (El Kala 36.79N > 36.6N).
- [ ] Slide 15: end with "supervised pilot, not autonomous operations."

## Q&A guardrails (say these exactly when needed)
- "This is a prototype decision-support system, not an operational fire service."
- "The score is heuristic evidence, not calibrated probability."
- "The spread is an illustrative scenario, not a calibrated fire perimeter."
- "The P04 certificate is not flight authorization."
- "No autonomous real-world dispatch."
- "Not specified / requires confirmation." (for PRD/certification/accuracy claims)

## Post-demo
- [ ] Save any jury questions not covered in `JURY_QA.md`.
- [ ] If code/demo changes are requested, update `FACT_TABLE.md` first, then slides.
- [ ] Keep `facts.json` and generated maps as reproducible evidence.
