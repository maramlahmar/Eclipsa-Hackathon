"""Explainable heuristic scoring and investigation triage for Phase 5."""

from __future__ import annotations

from collections import defaultdict
import copy
import math
from typing import Any

HYPOTHESES = ("H1_WILDFIRE", "H2_AGRICULTURAL_BURNING", "H3_INDUSTRIAL_HEAT", "H4_ISOLATED_ANOMALY")

DEFAULT_RULES: dict[str, Any] = {
    "scale": {"minimum": 0, "maximum": 100, "label": "experimental heuristic evidence points; not probability"},
    "source_reliability": {
        "phase1_phase3_validated_observations": 0.75,
        "phase3_temporal_summaries": 0.75,
        "phase4_rule_assessment": 0.70,
        "processed_osm_context": 0.55,
        "curated_eonet_context": 0.20,
        "missing_or_unavailable": 0.0,
    },
    "rule_specs": {
        "THERMAL-PERSISTENCE-001": {"family": "thermal_activity", "base_weight": 12, "reliability_key": "phase3_temporal_summaries"},
        "THERMAL-FRP-001": {"family": "thermal_activity", "base_weight": 12, "reliability_key": "phase1_phase3_validated_observations"},
        "CONTEXT-FOREST-NEAR-001": {"family": "mapped_vegetation", "base_weight": 20, "reliability_key": "processed_osm_context"},
        "CONTEXT-AGRICULTURE-NEAR-001": {"family": "mapped_agriculture", "base_weight": 14, "reliability_key": "processed_osm_context"},
        "CONTEXT-INDUSTRIAL-LANDUSE-NEAR-001": {"family": "mapped_industry", "base_weight": 14, "reliability_key": "processed_osm_context"},
        "EONET-CURATED-WILDFIRE-001": {"family": "curated_external_context", "base_weight": 8, "reliability_key": "curated_eonet_context"},
        "QUALITY-INVESTIGATION-001": {"family": "quality_review", "base_weight": 10, "reliability_key": "phase1_phase3_validated_observations"},
        "QUALITY-CONFIDENCE-UNKNOWN-001": {"family": "quality_review", "base_weight": 6, "reliability_key": "phase1_phase3_validated_observations"},
        "QUALITY-FRP-MISSING-001": {"family": "quality_review", "base_weight": 6, "reliability_key": "phase1_phase3_validated_observations"},
        "QUALITY-FRP-NEGATIVE-001": {"family": "quality_review", "base_weight": 7, "reliability_key": "phase1_phase3_validated_observations"},
        "QUALITY-DUPLICATE-CONFLICT-001": {"family": "quality_review", "base_weight": 8, "reliability_key": "phase1_phase3_validated_observations"},
        # Identical duplicate bookkeeping is traceability, not physical evidence.
        "QUALITY-DUPLICATE-PRESERVED-001": {"family": "quality_review", "base_weight": 0, "reliability_key": "phase1_phase3_validated_observations"},
        "ISOLATION-PERSISTENCE-COUNTER-001": {"family": "temporal_isolation", "base_weight": 18, "reliability_key": "phase3_temporal_summaries"},
        "ISOLATION-SPARSE-SIGNAL-001": {"family": "temporal_isolation", "base_weight": 14, "reliability_key": "phase3_temporal_summaries"},
        "P5-FRP-INTENSITY-001": {"family": "thermal_activity", "base_weight": 6, "reliability_key": "phase1_phase3_validated_observations"},
        "P5-FRP-TREND-001": {"family": "thermal_activity", "base_weight": 4, "reliability_key": "phase1_phase3_validated_observations"},
        "P5-OBSERVATION-FREQUENCY-001": {"family": "thermal_activity", "base_weight": 4, "reliability_key": "phase3_temporal_summaries"},
        "P5-FOOTPRINT-CHANGE-001": {"family": "temporal_activity", "base_weight": 10, "reliability_key": "phase3_temporal_summaries"},
        "P5-UNCERTAIN-ASSOCIATION-001": {"family": "association_uncertainty", "base_weight": 8, "reliability_key": "phase3_temporal_summaries"},
        "P5-MISSING-FRP-001": {"family": "missing_information", "base_weight": 0, "reliability_key": "missing_or_unavailable"},
    },
    "family_caps": {
        "thermal_activity": 18,
        "mapped_vegetation": 14,
        "mapped_agriculture": 10,
        "mapped_industry": 10,
        "curated_external_context": 4,
        "quality_review": 12,
        "temporal_isolation": 14,
        "temporal_activity": 10,
        "association_uncertainty": 8,
        "missing_information": 0,
    },
    "scoring": {
        "maximum_single_contribution": 8,
        "frp_reference_mw": 100,
        "supported_min_net_score": 38,
        "supported_min_completeness_percent": 60,
    },
    "completeness_domains": ["thermal_measurements", "temporal_coverage", "quality_review", "hypothesis_specific_context", "independent_validation"],
    "priority": {
        "quality_component_max": 30,
        "quality_rate_reference": 0.10,
        "missing_context_points_each": 5,
        "missing_context_component_max": 15,
        "conflict_points_each": 15,
        "conflict_component_max": 30,
        "expansion_points_each": 2,
        "dynamics_component_max": 15,
        "uncertain_association_points_each": 1.5,
        "uncertainty_component_max": 10,
        "conditional_frp_component_max": 5,
        "high_min": 60,
        "medium_min": 30,
        "conditional_frp_reference_mw": 100,
    },
    "method_notes": [
        "Supporting and contradicting contributions are computed separately; net score is max(0, support minus contradiction).",
        "Evidence within the same family is proportionally scaled to one family cap per event and hypothesis to limit correlated double-counting.",
        "Each individual evidence contribution is capped before family aggregation.",
        "Missing evidence has zero score contribution and reduces completeness only; unavailable geography never becomes negative evidence.",
        "Priority is human-investigation triage, not fire severity. FRP intensity contributes at most five priority points and only with a separate quality or expansion signal.",
        "Weights, reliability values and thresholds are demonstrator defaults; they are not calibrated or operationally validated.",
    ],
}


def validate_rules_config(rules: dict[str, Any]) -> dict[str, Any]:
    """Validate editable JSON weights/thresholds without normalizing them silently."""
    if not isinstance(rules, dict):
        raise ValueError("scoring rules must be a JSON object")
    required = {"source_reliability", "rule_specs", "family_caps", "scoring", "priority"}
    if not required.issubset(rules):
        raise ValueError("scoring rules are missing required sections")
    cfg = copy.deepcopy(rules)
    for key, value in cfg["source_reliability"].items():
        val = _finite_number(value, f"reliability {key}")
        if not 0 <= val <= 1:
            raise ValueError(f"reliability {key} must be in [0, 1]")
    for rule_id, spec in cfg["rule_specs"].items():
        base = _finite_number(spec.get("base_weight"), f"weight {rule_id}")
        if base < 0:
            raise ValueError(f"weight {rule_id} must be non-negative")
        if spec.get("reliability_key") not in cfg["source_reliability"]:
            raise ValueError(f"rule {rule_id} references unknown reliability key")
        if spec.get("family") not in cfg["family_caps"]:
            raise ValueError(f"rule {rule_id} references unknown evidence family")
    for family, cap in cfg["family_caps"].items():
        if _finite_number(cap, f"family cap {family}") < 0:
            raise ValueError(f"family cap {family} must be non-negative")
    score = cfg["scoring"]
    for key in ("maximum_single_contribution", "frp_reference_mw", "supported_min_net_score", "supported_min_completeness_percent"):
        if _finite_number(score.get(key), f"scoring threshold {key}") < 0:
            raise ValueError(f"scoring threshold {key} must be non-negative")
    if float(score["frp_reference_mw"]) <= 0:
        raise ValueError("frp_reference_mw must be greater than zero")
    priority = cfg["priority"]
    for key, value in priority.items():
        if _finite_number(value, f"priority threshold {key}") < 0:
            raise ValueError(f"priority threshold {key} must be non-negative")
    if float(priority["high_min"]) > 100 or float(priority["medium_min"]) > float(priority["high_min"]):
        raise ValueError("priority thresholds must be ordered within 0–100")
    if float(score["supported_min_completeness_percent"]) > 100:
        raise ValueError("supported completeness threshold must be within 0–100")
    return cfg


def _finite_number(value: Any, field: str) -> float:
    try:
        result = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field} must be numeric: {value!r}") from exc
    if not math.isfinite(result):
        raise ValueError(f"{field} must be finite: {value!r}")
    return result


def _rule_spec(rule_id: str, rules: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    specs = rules.get("rule_specs", {})
    if rule_id in specs:
        return rule_id, specs[rule_id]
    if rule_id.startswith("MISSING-"):
        return "MISSING-*", {"family": "missing_information", "base_weight": 0, "reliability_key": "missing_or_unavailable"}
    raise ValueError(f"Unrecognized Phase 4/5 evidence rule: {rule_id!r}")


def score_ledger(rows: list[dict[str, Any]], rules: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """Add capped numerical contributions while retaining every evidence row."""
    cfg = validate_rules_config(rules or DEFAULT_RULES)
    prepared: list[dict[str, Any]] = []
    for source in rows:
        row = dict(source)
        polarity = str(row.get("polarity", ""))
        if polarity not in {"supporting", "contradicting", "missing"}:
            raise ValueError(f"Unexpected evidence polarity: {polarity!r}")
        rule_id = str(row.get("rule_id", ""))
        spec_id, spec = _rule_spec(rule_id, cfg)
        family = str(spec["family"])
        base = _finite_number(row.get("base_weight_override", spec.get("base_weight", 0)), "base weight")
        if base < 0:
            raise ValueError("base weight must be non-negative")
        multiplier = _finite_number(row.get("contribution_multiplier", 1), "contribution multiplier")
        if multiplier < 0:
            raise ValueError("contribution multiplier must be non-negative")
        reliability_key = str(spec.get("reliability_key", "missing_or_unavailable"))
        reliability = _finite_number(cfg["source_reliability"].get(reliability_key, 0), "reliability")
        if not 0 <= reliability <= 1:
            raise ValueError("reliability must be in [0, 1]")
        item_cap = _finite_number(cfg["scoring"]["maximum_single_contribution"], "item cap")
        unsigned = min(item_cap, base * reliability * multiplier) if polarity != "missing" else 0.0
        signed = unsigned if polarity == "supporting" else -unsigned if polarity == "contradicting" else 0.0
        row.update({
            "evidence_family": family,
            "matched_rule_spec": spec_id,
            "evidence_reliability": reliability,
            "raw_score_contribution": round(signed, 6),
            "score_contribution": round(signed, 6),
            "family_cap": float(cfg["family_caps"].get(family, 0)),
            "contribution_note": "missing evidence contributes zero; see completeness" if polarity == "missing" else "awaiting family correlation cap",
        })
        prepared.append(row)

    groups: dict[tuple[str, str, str, str], list[int]] = defaultdict(list)
    for i, row in enumerate(prepared):
        if row["polarity"] != "missing" and row["raw_score_contribution"] != 0:
            direction = "supporting" if row["raw_score_contribution"] > 0 else "contradicting"
            groups[(str(row.get("event_id", "")), str(row.get("hypothesis_id", "")), row["evidence_family"], direction)].append(i)
    for (_, _, family, _), indices in groups.items():
        cap = _finite_number(cfg["family_caps"].get(family, 0), "family cap")
        total = sum(abs(float(prepared[i]["raw_score_contribution"])) for i in indices)
        factor = min(1.0, cap / total) if total > 0 else 0.0
        for i in indices:
            row = prepared[i]
            value = float(row["raw_score_contribution"]) * factor
            row["score_contribution"] = round(value, 6)
            row["contribution_note"] = "family cap applied to correlated evidence" if factor < 1 else "within configured rule and family caps"
    return prepared


def completeness_percent(
    *, thermal_fraction: float, temporal_fraction: float, quality_available: bool,
    hypothesis_context_available: bool, independent_validation_available: bool,
) -> float:
    values = [
        min(1.0, max(0.0, _finite_number(thermal_fraction, "thermal completeness"))),
        min(1.0, max(0.0, _finite_number(temporal_fraction, "temporal completeness"))),
        float(bool(quality_available)), float(bool(hypothesis_context_available)),
        float(bool(independent_validation_available)),
    ]
    return round(100 * sum(values) / len(values), 2)


def assess_hypothesis(
    event_id: str, hypothesis_id: str, rows: list[dict[str, Any]], completeness: float,
    rules: dict[str, Any] | None = None,
) -> dict[str, Any]:
    cfg = validate_rules_config(rules or DEFAULT_RULES)
    if hypothesis_id not in HYPOTHESES:
        raise ValueError(f"Unexpected hypothesis: {hypothesis_id!r}")
    selected = [r for r in rows if str(r.get("event_id")) == event_id and str(r.get("hypothesis_id")) == hypothesis_id]
    if any(r.get("event_id") != event_id or r.get("hypothesis_id") != hypothesis_id for r in selected):
        raise ValueError("Evidence group mismatch")
    support = sum(float(r["score_contribution"]) for r in selected if r["polarity"] == "supporting")
    contradiction = -sum(float(r["score_contribution"]) for r in selected if r["polarity"] == "contradicting")
    informative = [r for r in selected if r["polarity"] != "missing" and abs(float(r["score_contribution"])) > 0]
    net = max(0.0, support - contradiction)
    if support == 0 and contradiction == 0:
        status = "INSUFFICIENT_EVIDENCE"
        support_score = contradiction_score = net_score = None
    elif support > 0 and contradiction > 0:
        status = "CONFLICTING_EVIDENCE"
        support_score, contradiction_score, net_score = support, contradiction, net
    elif contradiction > 0:
        status = "CONTRADICTED_BY_EVIDENCE"
        support_score, contradiction_score, net_score = support, contradiction, net
    elif support >= float(cfg["scoring"]["supported_min_net_score"]) and completeness >= float(cfg["scoring"]["supported_min_completeness_percent"]):
        status = "SUPPORTED_BY_EVIDENCE"
        support_score, contradiction_score, net_score = support, contradiction, net
    else:
        status = "WEAK_EVIDENCE"
        support_score, contradiction_score, net_score = support, contradiction, net
    quality = None
    denominator = sum(abs(float(r["score_contribution"])) for r in informative)
    if denominator:
        quality = round(100 * sum(abs(float(r["score_contribution"])) * float(r["evidence_reliability"]) for r in informative) / denominator, 2)
    conflict_ratio = (min(support, contradiction) / max(support, contradiction)) if max(support, contradiction) else 0.0
    uncertainty = round(min(100.0, max(0.0, (100.0 - completeness) * 0.7 + conflict_ratio * 100 * 0.3)), 2)
    return {
        "event_id": event_id, "hypothesis_id": hypothesis_id, "assessment_status": status,
        "support_score_0_100": _round_or_none(support_score),
        "contradicting_contribution_0_100": _round_or_none(contradiction_score),
        "net_heuristic_score_0_100": _round_or_none(net_score),
        "evidence_completeness_percent": round(float(completeness), 2),
        "evidence_quality_percent": quality,
        "uncertainty_index_0_100": uncertainty,
        "supporting_evidence_count": sum(r["polarity"] == "supporting" for r in selected),
        "contradicting_evidence_count": sum(r["polarity"] == "contradicting" for r in selected),
        "missing_evidence_count": sum(r["polarity"] == "missing" for r in selected),
        "scored_evidence_count": len(informative),
        "evidence_ids": "|".join(str(r.get("evidence_id", "")) for r in selected if r.get("evidence_id")),
        "interpretation": "experimental heuristic evidence points; not probability or confirmed incident status",
    }


def prioritize_event(
    metrics: dict[str, Any], hypothesis_scores: list[dict[str, Any]],
    *, missing_specific_context_count: int, uncertain_association_count: int,
    completeness_percent_value: float, rules: dict[str, Any] | None = None,
) -> dict[str, Any]:
    cfg = validate_rules_config(rules or DEFAULT_RULES)["priority"]
    obs = max(0.0, _finite_number(metrics.get("observation_count", 0), "observation count"))
    if obs == 0 or completeness_percent_value <= 0:
        return {"priority_score_0_100": None, "priority_category": "INSUFFICIENT_INFORMATION",
                "priority_interpretation": "human investigation information priority, not fire severity"}
    investigation = max(0.0, _finite_number(metrics.get("investigation_required_count", 0), "investigation required count"))
    missing_frp = max(0.0, _finite_number(metrics.get("missing_frp_count", 0), "missing FRP count"))
    low_conf = max(0.0, _finite_number(metrics.get("low_confidence_count", 0), "low confidence count"))
    bad_rate = max(investigation, missing_frp, low_conf) / obs  # max prevents correlated quality fields stacking.
    quality = min(float(cfg["quality_component_max"]), bad_rate / float(cfg["quality_rate_reference"]) * float(cfg["quality_component_max"]))
    missing_context = min(float(cfg["missing_context_component_max"]), max(0, int(missing_specific_context_count)) * float(cfg["missing_context_points_each"]))
    conflicts = sum(1 for r in hypothesis_scores if float(r.get("support_score_0_100") or 0) > 0 and float(r.get("contradicting_contribution_0_100") or 0) > 0)
    conflict_component = min(float(cfg["conflict_component_max"]), conflicts * float(cfg["conflict_points_each"]))
    expansions = max(0, int(metrics.get("footprint_expansion_windows", 0)))
    dynamics = min(float(cfg["dynamics_component_max"]), expansions * float(cfg["expansion_points_each"]))
    uncertain_component = min(float(cfg["uncertainty_component_max"]), max(0, uncertain_association_count) * float(cfg["uncertain_association_points_each"]))
    median_frp = max(0.0, _finite_number(metrics.get("positive_frp_median_mw", 0) or 0, "median FRP"))
    separate_signal = bad_rate > 0 or expansions > 0
    frp_component = min(float(cfg["conditional_frp_component_max"]), median_frp / float(cfg["conditional_frp_reference_mw"]) * float(cfg["conditional_frp_component_max"])) if separate_signal else 0.0
    score = min(100.0, quality + missing_context + conflict_component + dynamics + uncertain_component + frp_component)
    if score >= float(cfg["high_min"]):
        category = "HIGH_PRIORITY"
    elif score >= float(cfg["medium_min"]):
        category = "MEDIUM_PRIORITY"
    else:
        category = "LOW_PRIORITY"
    return {
        "priority_score_0_100": round(score, 2), "priority_category": category,
        "quality_review_component": round(quality, 2), "missing_context_component": round(missing_context, 2),
        "conflicting_evidence_component": round(conflict_component, 2),
        "footprint_dynamics_component": round(dynamics, 2),
        "uncertain_association_component": round(uncertain_component, 2),
        "conditional_frp_component": round(frp_component, 2),
        "priority_interpretation": "human investigation information priority, not fire severity",
    }


def _round_or_none(value: float | None) -> float | None:
    return None if value is None else round(min(100.0, max(0.0, float(value))), 2)
