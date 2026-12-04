from earth_intelligence.risk.eti import estimate_eti


def test_eti_is_interval_not_exact():
    result = estimate_eti({
        "intersections": [{"zone_id": "Z1", "intersects": True, "horizon_hours": 3}]
    }, "Z1")
    assert result["eti_status"] == "bounded_interval"
    assert result["eti_hours_min"] == 1
    assert result["eti_hours_max"] == 3


def test_eti_unavailable_without_intersection():
    result = estimate_eti({"intersections": []})
    assert result["eti_status"] == "unavailable"
    assert result["eti_hours_max"] is None
