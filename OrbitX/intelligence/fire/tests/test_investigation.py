from __future__ import annotations

from intelligence.fire.investigation import (
    HYPOTHESES, InvestigationRules, evaluate_event,
)


def trace():
    return {
        "event": ("det-1", "det-2"), "rows": ("4", "5", "6"),
        "clusters": ("dbscan-window-a-cluster-0", "dbscan-window-b-cluster-1"),
        "investigation_required_count": ("det-2",),
        "investigation_required_count_rows": ("5", "6"),
        "positive_frp": ("det-1",), "positive_frp_rows": ("4",),
    }


def metrics(**updates):
    result = {
        "cluster_node_count": 4, "observation_count": 20,
        "positive_frp_count": 18, "investigation_required_count": 0,
        "unknown_confidence_count": 0, "missing_frp_count": 0,
        "negative_frp_count": 0, "duplicate_payload_conflict_count": 0,
        "duplicate_group_count": 0,
    }
    result.update(updates)
    return result


def assess(metric_overrides=None, context=None, eonet=None):
    return evaluate_event(
        event_id="P01-TEMP-00001", metrics=metrics(**(metric_overrides or {})),
        contextual_matches=context or [], eonet_matches=eonet or [], trace=trace(),
        rules=InvestigationRules(),
    )


def test_every_event_assessment_contains_all_four_hypotheses_and_missing_evidence():
    results = assess()
    assert tuple(a.hypothesis_id for a in results) == HYPOTHESES
    assert all(a.status in {
        "SUPPORTED_BY_EVIDENCE", "WEAK_EVIDENCE", "CONTRADICTED_BY_EVIDENCE", "INSUFFICIENT_EVIDENCE"
    } for a in results)
    assert all(a.missing_evidence for a in results)
    assert all(a.event_id == "P01-TEMP-00001" for a in results)


def test_specific_forest_context_supports_wildfire_hypothesis_with_traceability():
    results = assess(context=[{
        "layer": "forests", "osm_id": "osm-wood-7", "category": "forest",
        "name": "", "distance_km": 0.8, "cluster_id": "dbscan-window-a-cluster-0",
    }])
    wildfire = results[0]
    assert wildfire.status == "SUPPORTED_BY_EVIDENCE"
    finding = next(e for e in wildfire.supporting_evidence if e.rule_id == "CONTEXT-FOREST-NEAR-001")
    assert finding.context_feature_id == "osm-wood-7"
    assert finding.distance_km == 0.8
    assert finding.detection_ids == ("det-1", "det-2")
    assert finding.source_row_numbers == ("4", "5", "6")


def test_agriculture_and_industrial_landuse_are_weak_context_not_confirmations():
    results = assess(context=[
        {"layer": "landuse", "osm_id": "farm-1", "category": "farmland", "distance_km": 1.2, "cluster_id": "c1"},
        {"layer": "landuse", "osm_id": "plant-1", "category": "industrial", "distance_km": 0.9, "cluster_id": "c2"},
    ])
    assert results[1].status == "WEAK_EVIDENCE"
    assert results[2].status == "WEAK_EVIDENCE"
    assert any(e.rule_id == "CONTEXT-AGRICULTURE-NEAR-001" for e in results[1].supporting_evidence)
    assert any(e.rule_id == "CONTEXT-INDUSTRIAL-LANDUSE-NEAR-001" for e in results[2].supporting_evidence)


def test_curated_eonet_match_is_explicitly_weak_contextual_evidence():
    results = assess(eonet=[{"event_id": "EONET-9", "title": "curated fire", "distance_km": 2.4, "cluster_id": "c1"}])
    wildfire = results[0]
    finding = next(e for e in wildfire.supporting_evidence if e.rule_id == "EONET-CURATED-WILDFIRE-001")
    assert finding.strength == "weak"
    assert "not an independent or live confirmation" in finding.description


def test_quality_flags_and_persistence_conflict_produce_weak_not_forced_status():
    results = assess({"investigation_required_count": 1})
    anomaly = results[3]
    assert anomaly.status == "WEAK_EVIDENCE"
    assert anomaly.supporting_evidence
    assert anomaly.contradicting_evidence
    quality = next(e for e in anomaly.supporting_evidence if e.rule_id == "QUALITY-INVESTIGATION-001")
    assert quality.detection_ids == ("det-2",)
    assert quality.source_row_numbers == ("5", "6")


def test_sparse_uncertain_event_stays_insufficient_or_weak_and_context_unknown():
    results = assess({
        "cluster_node_count": 1, "observation_count": 2, "positive_frp_count": 0,
    })
    assert all(a.status == "INSUFFICIENT_EVIDENCE" for a in results[:3])
    assert results[3].status == "WEAK_EVIDENCE"
    assert any(e.rule_id == "MISSING-MAPPED-VEGETATION-CONTEXT-001" for e in results[0].missing_evidence)
    assert "unknown, not absent" in next(e.description for e in results[1].missing_evidence if e.rule_id == "MISSING-MAPPED-AGRICULTURAL-CONTEXT-001")


def test_investigation_rules_validate_thresholds():
    try:
        InvestigationRules(context_proximity_km=-1)
    except ValueError as exc:
        assert "non-negative" in str(exc)
    else:
        raise AssertionError("negative spatial threshold should be rejected")
