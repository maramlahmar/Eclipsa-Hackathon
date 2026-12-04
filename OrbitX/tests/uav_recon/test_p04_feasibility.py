from pathlib import Path

from backend.uav_recon import (
    Decision,
    Depot,
    DroneGuardianService,
    MissionRequest,
    UAVProfile,
    WindSample,
)
from backend.uav_recon.schemas import WindCoverageStatus
from backend.uav_recon.wind_model import bearing_deg, haversine_km, wind_components


def test_haversine_and_bearing_basic():
    # roughly 111 km per degree latitude
    d = haversine_km(36.0, 4.0, 37.0, 4.0)
    assert 110.0 < d < 112.5
    b = bearing_deg(36.0, 4.0, 36.0, 5.0)
    assert 80.0 < b < 100.0


def test_wind_components_headwind_tailwind_crosswind():
    profile_speed = 65.0
    # wind from north (0 deg) while traveling north => headwind
    head = wind_components(0.0, WindSample(wind_speed_kmh=10.0, wind_bearing_deg=0.0, coverage_status=WindCoverageStatus.OK), profile_speed)
    assert head.headwind_kmh > 9.9
    assert head.ground_speed_kmh < profile_speed
    # wind from south while traveling north => tailwind
    tail = wind_components(0.0, WindSample(wind_speed_kmh=10.0, wind_bearing_deg=180.0, coverage_status=WindCoverageStatus.OK), profile_speed)
    assert tail.tailwind_kmh > 9.9
    assert tail.ground_speed_kmh > profile_speed
    # wind from east while traveling north => crosswind
    cross = wind_components(0.0, WindSample(wind_speed_kmh=10.0, wind_bearing_deg=90.0, coverage_status=WindCoverageStatus.OK), profile_speed)
    assert cross.crosswind_kmh > 9.9


def _depots():
    return [
        Depot(depot_id="DEPOT-TIZI", name="Tizi", latitude=36.7118, longitude=4.0459),
        Depot(depot_id="DEPOT-TARF", name="Tarf", latitude=36.7672, longitude=8.3138),
    ]


def test_missing_or_out_of_coverage_wind_is_not_go():
    req = MissionRequest(
        incident_id="INC-1",
        target_latitude=36.75,
        target_longitude=4.5,
        inspection_duration_min=10,
        depots=_depots(),
        wind=WindSample(coverage_status=WindCoverageStatus.OUT_OF_COVERAGE, note="outside"),
    )
    svc = DroneGuardianService()
    cert = svc.evaluate(req)
    assert cert.selected_decision != Decision.GO
    assert all(e.decision != Decision.GO for e in cert.depots_evaluated)
    assert any("out of coverage" in (c.message.lower() + " " + (c.value or "").__str__().lower()) or not c.passed for e in cert.depots_evaluated for c in e.constraints)


def test_go_decision_with_safe_wind():
    req = MissionRequest(
        incident_id="INC-2",
        target_latitude=36.72,
        target_longitude=4.2,  # close to Tizi
        inspection_duration_min=10,
        depots=_depots(),
        wind=WindSample(wind_speed_kmh=10.0, wind_bearing_deg=90.0, coverage_status=WindCoverageStatus.OK, source="test"),
    )
    cert = DroneGuardianService().evaluate(req)
    assert cert.selected_decision == Decision.GO
    assert cert.selected_depot_id == "DEPOT-TIZI"
    selected = cert.depots_evaluated[0]
    assert selected.reserve_satisfied is True
    assert selected.total_energy_pct is not None
    assert selected.remaining_energy_pct >= selected.required_reserve_pct


def test_no_go_when_wind_exceeds_limit():
    req = MissionRequest(
        incident_id="INC-3",
        target_latitude=36.72,
        target_longitude=4.2,
        inspection_duration_min=10,
        depots=_depots(),
        wind=WindSample(wind_speed_kmh=60.0, wind_bearing_deg=0.0, coverage_status=WindCoverageStatus.OK, source="test"),
    )
    cert = DroneGuardianService().evaluate(req)
    assert cert.selected_decision == Decision.NO_GO
    assert all(e.decision == Decision.NO_GO for e in cert.depots_evaluated)


def test_certificate_has_required_fields():
    req = MissionRequest(
        incident_id="INC-4",
        target_latitude=36.75,
        target_longitude=4.5,
        inspection_duration_min=8,
        depots=_depots(),
        wind=WindSample(wind_speed_kmh=5.0, wind_bearing_deg=180.0, coverage_status=WindCoverageStatus.OK),
    )
    cert = DroneGuardianService().evaluate(req)
    assert cert.certificate_version
    assert cert.generated_at_utc
    assert cert.incident_id == "INC-4"
    assert cert.target["latitude"] == 36.75
    assert cert.uav_profile.uav_model == "Atlas-Recon-X1"
    assert len(cert.depots_evaluated) == 2
    assert cert.human_review_required is True
    for e in cert.depots_evaluated:
        assert e.outbound.distance_km >= 0
        assert e.required_reserve_pct == 20.0
        assert isinstance(e.constraints, list) and e.constraints


def test_engine_loads_organizer_depots_and_marks_wind_out_of_coverage():
    # default engine uses prepared organizer files; depots are at 36.71/36.77 lat but wind grid max lat is 36.6
    svc = DroneGuardianService()
    depots = svc.load_depots()
    assert len(depots) == 2
    req = MissionRequest(incident_id="INC-REAL", target_latitude=36.75, target_longitude=4.5, inspection_duration_min=10)
    cert = svc.evaluate(req)
    # target 36.75 is outside wind grid max lat 36.6 -> out of coverage
    assert cert.selected_decision != Decision.GO
