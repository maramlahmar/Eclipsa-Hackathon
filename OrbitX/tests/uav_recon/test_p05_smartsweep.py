from backend.uav_recon import CoverageRequest, SmartSweepService


def _square(lat=36.75, lon=3.05, d=0.01):
    # ~1km box roughly
    return [
        [lat, lon],
        [lat, lon + d],
        [lat + d, lon + d],
        [lat + d, lon],
        [lat, lon],
    ]


def test_coverage_plan_spacing_and_metrics():
    svc = SmartSweepService()
    req = CoverageRequest(incident_id="INC-P5", target_polygon=_square(), sensor_swath_m=450.0, overlap=0.2)
    plan = svc.plan(req)
    assert plan.route_spacing_m == 360.0
    assert plan.target_area_m2 > 0
    assert 0 <= plan.coverage_pct <= 100
    assert plan.covered_area_m2 <= plan.target_area_m2 + 1.0
    assert plan.uncovered_area_m2 >= -1.0
    assert len(plan.route) >= 2
    assert plan.estimated_duration_min > 0


def test_simulation_deterministic_and_fields():
    svc = SmartSweepService()
    plan = svc.plan(CoverageRequest(target_polygon=_square(), sensor_swath_m=450.0, overlap=0.2))
    s1 = svc.simulate(plan, cruise_speed_kmh=65.0, tick_s=5.0)
    s2 = svc.simulate(plan, cruise_speed_kmh=65.0, tick_s=5.0)
    assert s1.deterministic is True
    assert len(s1.frames) == len(s2.frames)
    assert s1.frames[0].model_dump() == s2.frames[0].model_dump()
    assert s1.frames[-1].model_dump() == s2.frames[-1].model_dump()
    last = s1.frames[-1]
    assert last.phase == "complete"
    assert last.progress_pct == 100.0
    assert 0 <= last.battery_pct <= 100
    assert last.coverage_pct <= plan.coverage_pct + 0.01
