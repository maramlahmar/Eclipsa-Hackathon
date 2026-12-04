from __future__ import annotations

import copy

import pytest

from intelligence.fire.scoring import (
    DEFAULT_RULES, assess_hypothesis, prioritize_event, score_ledger,
)


def evidence(rule, polarity="supporting", **extra):
    row = {
        "evidence_id": "ev-1", "event_id": "evt-1", "hypothesis_id": "H1_WILDFIRE",
        "polarity": polarity, "strength": "weak", "rule_id": rule,
        "description": "measured evidence", "source": "Phase 3 temporal summaries",
        "detection_ids": "det-1", "source_row_numbers": "4|5", "cluster_ids": "cluster-1",
    }
    row.update(extra)
    return row


def test_support_contradiction_missing_and_uncertainty_are_separate():
    rows = score_ledger([
        evidence("THERMAL-FRP-001"),
        evidence("ISOLATION-PERSISTENCE-COUNTER-001", "contradicting", hypothesis_id="H1_WILDFIRE"),
        evidence("MISSING-WILDFIRE-GROUND-TRUTH-001", "missing"),
    ])
    result = assess_hypothesis("evt-1", "H1_WILDFIRE", rows, completeness=60)
    assert result["support_score_0_100"] > 0
    assert result["contradicting_contribution_0_100"] > 0
    assert result["net_heuristic_score_0_100"] == 0
    assert result["assessment_status"] == "CONFLICTING_EVIDENCE"
    assert result["missing_evidence_count"] == 1
    missing = next(r for r in rows if r["polarity"] == "missing")
    assert missing["score_contribution"] == 0


def test_correlated_evidence_is_capped_by_family_and_keeps_all_trace_rows():
    rows = score_ledger([
        evidence("CONTEXT-FOREST-NEAR-001", evidence_id=f"ev-{i}", context_feature_id=f"osm-{i}")
        for i in range(20)
    ])
    assert len(rows) == 20
    assert sum(r["score_contribution"] for r in rows) == pytest.approx(14.0)
    assert all(r["detection_ids"] == "det-1" and r["source_row_numbers"] == "4|5" for r in rows)
    assert all("family cap" in r["contribution_note"] for r in rows)


def test_all_four_hypotheses_can_be_scored_independently():
    rows = []
    for hypothesis, rule in [
        ("H1_WILDFIRE", "CONTEXT-FOREST-NEAR-001"),
        ("H2_AGRICULTURAL_BURNING", "CONTEXT-AGRICULTURE-NEAR-001"),
        ("H3_INDUSTRIAL_HEAT", "CONTEXT-INDUSTRIAL-LANDUSE-NEAR-001"),
        ("H4_ISOLATED_ANOMALY", "QUALITY-INVESTIGATION-001"),
    ]:
        rows.append(evidence(rule, hypothesis_id=hypothesis))
    scored = score_ledger(rows)
    results = [assess_hypothesis("evt-1", h, scored, completeness=80) for h in (
        "H1_WILDFIRE", "H2_AGRICULTURAL_BURNING", "H3_INDUSTRIAL_HEAT", "H4_ISOLATED_ANOMALY")]
    assert all(row["support_score_0_100"] is not None for row in results)
    assert len({row["hypothesis_id"] for row in results}) == 4


def test_missing_only_returns_insufficient_not_a_fabricated_zero_score():
    rows = score_ledger([evidence("MISSING-WILDFIRE-GROUND-TRUTH-001", "missing")])
    result = assess_hypothesis("evt-1", "H1_WILDFIRE", rows, completeness=20)
    assert result["assessment_status"] == "INSUFFICIENT_EVIDENCE"
    assert result["support_score_0_100"] is None
    assert result["net_heuristic_score_0_100"] is None


def test_extreme_frp_multiplier_stays_finite_and_single_item_capped():
    row = evidence("P5-FRP-INTENSITY-001", contribution_multiplier=1.0e300)
    result = score_ledger([row])[0]
    assert result["score_contribution"] <= DEFAULT_RULES["scoring"]["maximum_single_contribution"]
    assert result["score_contribution"] >= 0


def test_duplicate_preservation_does_not_gain_anomaly_points():
    result = score_ledger([evidence("QUALITY-DUPLICATE-PRESERVED-001")])[0]
    assert result["score_contribution"] == 0


def test_missing_context_never_creates_negative_contribution():
    result = score_ledger([evidence("MISSING-MAPPED-VEGETATION-CONTEXT-001", "missing")])[0]
    assert result["raw_score_contribution"] == 0
    assert result["score_contribution"] == 0


def test_high_frp_alone_cannot_create_high_investigation_priority():
    result = prioritize_event(
        {"observation_count": 100, "positive_frp_median_mw": 1.0e8,
         "investigation_required_count": 0, "missing_frp_count": 0,
         "low_confidence_count": 0, "footprint_expansion_windows": 0},
        [], missing_specific_context_count=0, uncertain_association_count=0,
        completeness_percent_value=80,
    )
    assert result["conditional_frp_component"] == 0  # only considered alongside a separate signal
    assert result["priority_category"] != "HIGH_PRIORITY"


def test_investigation_priority_is_separate_from_hypothesis_score_and_traceable():
    result = prioritize_event(
        {"observation_count": 100, "positive_frp_median_mw": 80,
         "investigation_required_count": 20, "missing_frp_count": 10,
         "low_confidence_count": 0, "footprint_expansion_windows": 5},
        [{"support_score_0_100": 20, "contradicting_contribution_0_100": 12}],
        missing_specific_context_count=2, uncertain_association_count=2,
        completeness_percent_value=50,
    )
    assert result["priority_category"] == "HIGH_PRIORITY"
    assert result["priority_score_0_100"] > 60
    assert "not fire severity" in result["priority_interpretation"]


def test_invalid_polarity_unknown_rule_and_nonfinite_input_fail_loudly():
    with pytest.raises(ValueError, match="polarity"):
        score_ledger([evidence("THERMAL-FRP-001", "positive")])
    with pytest.raises(ValueError, match="Unrecognized"):
        score_ledger([evidence("UNEXPECTED-RULE-999")])
    with pytest.raises(ValueError, match="finite"):
        prioritize_event({"observation_count": 1, "positive_frp_median_mw": float("inf")}, [], missing_specific_context_count=0, uncertain_association_count=0, completeness_percent_value=20)


def test_deterministic_input_rows_produce_deterministic_contributions():
    source = [evidence("THERMAL-FRP-001"), evidence("MISSING-WILDFIRE-GROUND-TRUTH-001", "missing")]
    assert score_ledger(source) == score_ledger(copy.deepcopy(source))
