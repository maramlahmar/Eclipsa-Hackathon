# VIGIFEU DZ — Jury Q&A (30 Questions)

Use these as concise, defensible answers. Rule: if a value is not verified in code/output, say **NOT SPECIFIED / REQUIRES CONFIRMATION**.

## P01 — Detection / clustering / evidence

**1. Is the 39.5 score a probability or confidence?**
No. It is a heuristic evidence score on a 0–100 scale (`net_heuristic_score_0_100`). It is not calibrated probability, not fire severity, and not model confidence. Evidence: `event_hypothesis_scores.csv`.

**2. Why DBSCAN instead of K-means or a neural classifier?**
DBSCAN finds arbitrarily shaped spatial clusters and does not require choosing the number of clusters. It also naturally leaves sparse points as noise. We do not have labeled wildfire ground truth in the organizer data, so an explainable rule-based pipeline is safer than an unvalidated classifier. Evidence: P01 pipeline/config; 5 km / 3 samples / 6h.

**3. Why eps=5 km, min_samples=3, 6-hour window?**
They are the selected P01 configuration from the experiment outputs: eps 5 km, min_samples 3, 6-hour temporal window. The choice balances merging nearby detections and avoiding isolated-pixel noise. The sensitivity/selection artifacts are in P01 experiments.

**4. What does "LOW priority" mean for P01-TEMP-00006?**
Priority 22.61 is LOW_PRIORITY, but it means low information priority for human review, not low fire danger. It is driven by missing context/footprint dynamics. P02/P03 handle threat urgency.

**5. Why keep 3,003 noise observations?**
Noise is information. An isolated thermal pixel may be a sensor artifact, a small fire, or an agricultural burn; deleting it would hide uncertainty. P01 keeps them traceable (15,000 total, 11,997 assigned, 3,003 noise).

**6. How do you handle false positives (agriculture/industry)?**
We do not force a single label. P01 evaluates four hypotheses: wildfire, agricultural burning, industrial heat, isolated anomaly. Each has supporting/contradicting evidence and an uncertainty statement. Human review is required.

**7. What proves P01 is not just a visual demo?**
It has concrete outputs: 7 temporal events, 28 hypothesis assessments, 247 evidence-ledger rows, and 79 passing P01 tests. The event used in the deck is a real P01 output (`P01-TEMP-00006`).

**8. Can P01 confirm a fire?**
No. It produces candidate events and evidence. Confirmation requires external/contextual validation and human/field review.

## P02 — Spread / forecast

**9. Is P02 a physics-based fire simulator?**
No. It is an illustrative wind-driven scenario model. The formula is `rate = 0.10 + 0.015*wind + 0.005*slope + 0.25*dryness` (km/h), capped at 5.0. Coefficients are provisional and not calibrated.

**10. Why is the model acceptable if not calibrated?**
Because it is labeled as a scenario, not truth. It exposes assumptions, uses conservative/explicit inputs, and produces horizons (1/3/6h) and an ETI interval. Calibration is listed as a roadmap item.

**11. How did you get 0.9805 km/h?**
Matched wind grid record WIND-49 for the event: wind 37.4 km/h, slope 16.4°, dryness 0.95. Rate = 0.10 + 0.015*37.4 + 0.005*16.4 + 0.25*0.95 = 0.9805 km/h.

**12. Why is ETI (0,1] and not an exact time?**
The model uses discrete forecast horizons. GF-03 intersects the first 1-hour footprint, so the only defensible statement is that intersection occurs within (0,1] hour. Exact arrival time would be false precision.

**13. What if wind direction is wrong?**
The forecast would shift. That's why P02 states uncertainty and P06 monitors material wind changes. A live system would use refreshed weather and trigger reassessment/replan.

**14. Why ellipses/polygons instead of real fire perimeters?**
The prototype lacks calibrated fuels, suppression, and high-resolution terrain-fire behavior. Elliptical/scenario polygons communicate directional risk while making uncertainty explicit.

## P03 — Alerts

**15. Why not just send an alert for every update?**
That creates alert fatigue. P03 uses trigger rules and SHA-256 dedupe fingerprints over alert meaning (excluding IDs/timestamps), with SQLite state storing prior state/history.

**16. What triggers an URGENT alert?**
When ETI is available and <= 1 hour (`urgent_eti_hours=1.0`). For El Kala, ETI is (0,1], so URGENT CRITICAL is emitted.

**17. Why is severity HIGH when P01 priority is LOW?**
They measure different things. P01 priority is information priority for review. The P03 demo severity input is HIGH because the threatened geofence (GF-03) is high priority; URGENT is rule-based from ETI. We state this explicitly.

**18. Are thresholds scientifically calibrated?**
No. FRP +25%, footprint +20%, ETI <= 1h are prototype defaults in code and must be calibrated with operators/historical data.

## P04 — UAV feasibility

**19. Why dispatch a drone at all?**
To obtain local ground truth: smoke/flame confirmation, local wind/spot-fire behavior, and geofence-threat verification. But dispatch is an operational decision; P04 only evaluates technical feasibility.

**20. What does P04 actually compute?**
Distance (haversine), bearing, wind components (head/tail/cross), effective ground speed, leg duration, energy %, total mission energy, reserve, and a GO/CONDITIONAL/NO_GO certificate. For El Tarf: 8.24 km, 33.36 min, 60.66% energy, 39.34% remaining, GO.

**21. Why is Tizi Ouzou NO_GO?**
It is 387.97 km away. Total mission time is 879.69 min, energy 1599.43% of the 55-min endurance, remaining reserve -1499.43%. It also fails crosswind/distance constraints.

**22. Can a GO certificate be used to launch?**
No. The certificate states simulation assessment only, not flight authorization. Depots are not authorized for real flight and availability is unknown. Human review is required.

**23. What's the crosswind issue?**
Backend default is 20 km/h; frontend scenario slider was 30 km/h. The PRD does not specify a certified crosswind limit. This is an explicit assumption and must be resolved.

**24. Why use a simple energy model?**
The organizer profile provides endurance/airspeed/reserve, not a battery discharge curve. We use proportional time/energy (`time/endurance`). It's transparent and conservative; a real model would need manufacturer data.

## P05 — Coverage

**25. Why 360 m spacing?**
`S = W(1-o)`. Sensor swath W=450 m, overlap o=0.2, so S=360 m. Source: `coverage_planner.py`.

**26. Does 100% coverage mean the mission is safe?**
No. It means polygon geometry coverage by the planned swath. It does not include terrain, obstacles, no-fly zones, or endurance. P04 must evaluate endurance.

**27. How does P05 affect P04?**
Scan time is mission time. The 8.23 km² plan needs 21.08 min scan; P04 total becomes 42.44 min with 22.83% reserve (GO). The 9.42 km² plan needs 25.20 min; reserve becomes 15.34% (NO_GO).

## P06 — Adaptation / safety

**28. Why did P06 return to base?**
Wind changed by +8.1 km/h (37.4→45.5, threshold 8) and target moved 0.672 km (threshold 0.5). P06 reassessed P04; P04 returned CONDITIONAL because wind coverage was unavailable at the target (outside wind-grid edge). Hard safety rule: do not continue.

**29. Why not continue when P04 is only CONDITIONAL?**
Because the missing evidence is safety-critical (wind at target). The system is conservative: uncertainty about wind is not permission to fly.

**30. What is the biggest limitation and the next step?**
The biggest visible limitation is the coarse wind grid (max lat 36.6N; El Kala is 36.79N), which causes conservative out-of-coverage decisions. Next steps: extend wind grid, wire P01/P02/P03 routes, calibrate P02/thresholds, integrate P05 scan into P04 automatically, and run a supervised pilot with authorities. No autonomous operations.
