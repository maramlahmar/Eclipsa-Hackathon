"""Deterministic, explainable four-hypothesis investigation for P01 events.

Assessments describe evidence compatibility only. They are not calibrated
classifications, probabilities, rankings, or confirmation of wildfire activity.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import hashlib
from typing import Any

HYPOTHESES = ("H1_WILDFIRE", "H2_AGRICULTURAL_BURNING", "H3_INDUSTRIAL_HEAT", "H4_ISOLATED_ANOMALY")
STATUSES = ("SUPPORTED_BY_EVIDENCE", "WEAK_EVIDENCE", "CONTRADICTED_BY_EVIDENCE", "INSUFFICIENT_EVIDENCE")


@dataclass(frozen=True, slots=True)
class InvestigationRules:
    context_proximity_km: float = 2.0
    eonet_proximity_km: float = 5.0
    eonet_temporal_tolerance_hours: float = 24.0
    persistent_min_cluster_nodes: int = 3
    persistent_min_observations: int = 10
    isolated_max_cluster_nodes: int = 1
    isolated_max_observations: int = 3

    def __post_init__(self) -> None:
        if min(self.context_proximity_km, self.eonet_proximity_km, self.eonet_temporal_tolerance_hours) < 0:
            raise ValueError("Distance and time thresholds must be non-negative")
        if min(self.persistent_min_cluster_nodes, self.persistent_min_observations) < 1:
            raise ValueError("Persistence thresholds must be positive")
        if min(self.isolated_max_cluster_nodes, self.isolated_max_observations) < 0:
            raise ValueError("Isolation thresholds must be non-negative")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class EvidenceFinding:
    evidence_id: str
    event_id: str
    hypothesis_id: str
    polarity: str  # supporting | contradicting | missing
    strength: str  # specific | weak | not_applicable
    rule_id: str
    description: str
    source: str
    detection_ids: tuple[str, ...] = ()
    source_row_numbers: tuple[str, ...] = ()
    cluster_ids: tuple[str, ...] = ()
    context_feature_id: str = ""
    context_feature_category: str = ""
    context_feature_name: str = ""
    distance_km: float | None = None

    @classmethod
    def create(cls, **kwargs: Any) -> "EvidenceFinding":
        key = "|".join(str(kwargs.get(k, "")) for k in ("event_id", "hypothesis_id", "polarity", "rule_id", "source", "context_feature_id", "description"))
        evidence_id = "P01-EV-" + hashlib.sha256(key.encode("utf-8")).hexdigest()[:14]
        return cls(evidence_id=evidence_id, **kwargs)


@dataclass(frozen=True, slots=True)
class HypothesisAssessment:
    event_id: str
    hypothesis_id: str
    status: str
    supporting_evidence: tuple[EvidenceFinding, ...] = field(default_factory=tuple)
    contradicting_evidence: tuple[EvidenceFinding, ...] = field(default_factory=tuple)
    missing_evidence: tuple[EvidenceFinding, ...] = field(default_factory=tuple)

    def to_row(self) -> dict[str, Any]:
        def as_json(items: tuple[EvidenceFinding, ...]) -> str:
            import json
            return json.dumps([{
                "evidence_id": e.evidence_id,
                "rule_id": e.rule_id,
                "description": e.description,
                "source": e.source,
                "strength": e.strength,
            } for e in items], ensure_ascii=False, sort_keys=True)
        return {
            "event_id": self.event_id,
            "hypothesis_id": self.hypothesis_id,
            "status": self.status,
            "supporting_evidence_count": len(self.supporting_evidence),
            "contradicting_evidence_count": len(self.contradicting_evidence),
            "missing_evidence_count": len(self.missing_evidence),
            "supporting_evidence_json": as_json(self.supporting_evidence),
            "contradicting_evidence_json": as_json(self.contradicting_evidence),
            "missing_evidence_json": as_json(self.missing_evidence),
        }


def assessment_status(findings: list[EvidenceFinding]) -> str:
    supports = [e for e in findings if e.polarity == "supporting"]
    contradicts = [e for e in findings if e.polarity == "contradicting"]
    specific_support = any(e.strength == "specific" for e in supports)
    if supports and contradicts:
        return "WEAK_EVIDENCE"
    if specific_support:
        return "SUPPORTED_BY_EVIDENCE"
    if supports:
        return "WEAK_EVIDENCE"
    if contradicts:
        return "CONTRADICTED_BY_EVIDENCE"
    return "INSUFFICIENT_EVIDENCE"


def evaluate_event(
    *,
    event_id: str,
    metrics: dict[str, Any],
    contextual_matches: list[dict[str, Any]],
    eonet_matches: list[dict[str, Any]],
    trace: dict[str, tuple[str, ...]],
    rules: InvestigationRules | None = None,
) -> list[HypothesisAssessment]:
    """Evaluate all four hypotheses without scoring or forcing a winner."""
    cfg = rules or InvestigationRules()
    findings: dict[str, list[EvidenceFinding]] = {hyp: [] for hyp in HYPOTHESES}
    event_detections = trace.get("event", ())
    event_rows = trace.get("rows", ())
    event_clusters = trace.get("clusters", ())

    def add(hypothesis: str, polarity: str, strength: str, rule_id: str, description: str,
            source: str, detection_ids: tuple[str, ...] = (), source_rows: tuple[str, ...] = (),
            cluster_ids: tuple[str, ...] = (), feature_id: str = "", category: str = "",
            name: str = "", distance: float | None = None) -> None:
        findings[hypothesis].append(EvidenceFinding.create(
            event_id=event_id, hypothesis_id=hypothesis, polarity=polarity, strength=strength,
            rule_id=rule_id, description=description, source=source,
            detection_ids=detection_ids, source_row_numbers=source_rows, cluster_ids=cluster_ids,
            context_feature_id=feature_id, context_feature_category=category,
            context_feature_name=name, distance_km=distance,
        ))

    persistent = (
        int(metrics.get("cluster_node_count", 0)) >= cfg.persistent_min_cluster_nodes
        and int(metrics.get("observation_count", 0)) >= cfg.persistent_min_observations
    )
    positive_frp = int(metrics.get("positive_frp_count", 0))
    generic_description = (
        f"Repeated thermal observations across {metrics.get('cluster_node_count', 0)} temporal cluster nodes "
        f"and {metrics.get('observation_count', 0)} detections; this is compatible with thermal activity "
        "but does not distinguish the cause."
    )
    for hypothesis in HYPOTHESES[:3]:
        if persistent:
            add(hypothesis, "supporting", "weak", "THERMAL-PERSISTENCE-001", generic_description,
                "Phase 3 temporal event summaries and cluster nodes", event_detections, event_rows, event_clusters)
        if positive_frp:
            add(hypothesis, "supporting", "weak", "THERMAL-FRP-001",
                f"{positive_frp} event observations have positive FRP; FRP indicates measured thermal intensity, not its cause.",
                "Phase 3 observation membership derived from normalized Phase 1 observations",
                trace.get("positive_frp", ()), trace.get("positive_frp_rows", ()), event_clusters)

    for match in contextual_matches:
        layer = str(match.get("layer", ""))
        if layer == "forests":
            hypothesis = "H1_WILDFIRE"
            rule = "CONTEXT-FOREST-NEAR-001"
            desc = "A mapped OSM forest/vegetation feature is near an event cluster centroid; this is land context, not evidence of a fire perimeter."
            strength = "specific"
        elif layer == "landuse" and match.get("category") in {"farmland", "orchard", "vineyard", "farmyard", "allotments"}:
            hypothesis = "H2_AGRICULTURAL_BURNING"
            rule = "CONTEXT-AGRICULTURE-NEAR-001"
            desc = "A mapped agricultural land-use feature is near an event cluster centroid; the map does not indicate that burning occurred."
            strength = "weak"
        elif layer == "landuse" and match.get("category") == "industrial":
            hypothesis = "H3_INDUSTRIAL_HEAT"
            rule = "CONTEXT-INDUSTRIAL-LANDUSE-NEAR-001"
            desc = "A mapped industrial land-use polygon is near an event cluster centroid; operating facilities and heat sources are unverified."
            strength = "weak"
        else:
            continue
        add(hypothesis, "supporting", strength, rule, desc,
            f"Processed Geofabrik/OSM {layer} layer; positive feature evidence only",
            event_detections, event_rows, tuple([str(match.get("cluster_id", ""))]),
            str(match.get("osm_id", "")), str(match.get("category", "")),
            str(match.get("name", "")), float(match.get("distance_km", 0.0)))

    for match in eonet_matches:
        add("H1_WILDFIRE", "supporting", "weak", "EONET-CURATED-WILDFIRE-001",
            "A curated/simulated EONET-like wildfire-category geometry is near in space and time; it is not an independent or live confirmation.",
            "Organizer curated/simulated EONET-like dataset",
            event_detections, event_rows, tuple([str(match.get("cluster_id", ""))]),
            str(match.get("event_id", "")), "wildfires", str(match.get("title", "")),
            float(match.get("distance_km", 0.0)))

    matched_context = {
        "H1_WILDFIRE": any(str(m.get("layer")) == "forests" for m in contextual_matches),
        "H2_AGRICULTURAL_BURNING": any(str(m.get("layer")) == "landuse" and m.get("category") in {"farmland", "orchard", "vineyard", "farmyard", "allotments"} for m in contextual_matches),
        "H3_INDUSTRIAL_HEAT": any(str(m.get("layer")) == "landuse" and m.get("category") == "industrial" for m in contextual_matches),
    }
    context_missing = {
        "H1_WILDFIRE": ("MISSING-MAPPED-VEGETATION-CONTEXT-001", "No nearby mapped forest/vegetation feature was matched in the available OSM layer; incomplete mapping means context is unknown, not absent."),
        "H2_AGRICULTURAL_BURNING": ("MISSING-MAPPED-AGRICULTURAL-CONTEXT-001", "No nearby mapped agricultural land-use feature was matched; incomplete mapping means context is unknown, not absent."),
        "H3_INDUSTRIAL_HEAT": ("MISSING-MAPPED-INDUSTRIAL-CONTEXT-001", "No nearby mapped industrial land-use feature was matched; incomplete mapping means context is unknown, not absent."),
    }
    for hypothesis, matched in matched_context.items():
        if not matched:
            rule, description = context_missing[hypothesis]
            add(hypothesis, "missing", "not_applicable", rule, description,
                "Processed Geofabrik/OSM contextual layer; documented incomplete spatial coverage",
                event_detections, event_rows, event_clusters)
    if not eonet_matches:
        add("H1_WILDFIRE", "missing", "not_applicable", "MISSING-CURATED-EONET-MATCH-001",
            "No temporally and geographically matched curated wildfire-category geometry was identified; this does not rule out wildfire activity.",
            "Organizer curated/simulated EONET-like dataset", event_detections, event_rows, event_clusters)

    # Quality evidence is an explicit reason for review, not proof of an anomaly.
    quality_metrics = [
        ("investigation_required_count", "QUALITY-INVESTIGATION-001", "observations carry investigation_required validation status"),
        ("unknown_confidence_count", "QUALITY-CONFIDENCE-UNKNOWN-001", "observations have unknown or missing confidence class"),
        ("missing_frp_count", "QUALITY-FRP-MISSING-001", "observations have missing FRP"),
        ("negative_frp_count", "QUALITY-FRP-NEGATIVE-001", "observations have negative FRP sentinel values"),
        ("duplicate_payload_conflict_count", "QUALITY-DUPLICATE-CONFLICT-001", "observations belong to conflicting duplicate payload groups"),
    ]
    for key, rule, label in quality_metrics:
        count = int(metrics.get(key, 0))
        if count:
            add("H4_ISOLATED_ANOMALY", "supporting", "weak", rule,
                f"{count} {label}; this indicates data-quality review need and does not by itself establish an anomalous physical source.",
                "Phase 1 validation fields preserved through Phase 2 assignments and Phase 3 membership",
                trace.get(key, event_detections), trace.get(key + "_rows", event_rows), event_clusters)
    if int(metrics.get("duplicate_group_count", 0)):
        add("H4_ISOLATED_ANOMALY", "supporting", "weak", "QUALITY-DUPLICATE-PRESERVED-001",
            f"{metrics['duplicate_group_count']} duplicate detection groups are represented in canonical observations; duplicate metadata is retained and identical duplicates are not counted twice as activity.",
            "Phase 3 observation membership duplicate_group_id/size and source_row_numbers_all",
            trace.get("duplicate_group_count", event_detections), trace.get("duplicate_group_count_rows", event_rows), event_clusters)

    if persistent:
        add("H4_ISOLATED_ANOMALY", "contradicting", "weak", "ISOLATION-PERSISTENCE-COUNTER-001",
            f"The event spans {metrics['cluster_node_count']} temporal cluster nodes and {metrics['observation_count']} observations, which is inconsistent with a strictly isolated single observation.",
            "Phase 3 temporal event summaries and cluster nodes", event_detections, event_rows, event_clusters)
    elif (int(metrics.get("cluster_node_count", 0)) <= cfg.isolated_max_cluster_nodes
          and int(metrics.get("observation_count", 0)) <= cfg.isolated_max_observations):
        add("H4_ISOLATED_ANOMALY", "supporting", "weak", "ISOLATION-SPARSE-SIGNAL-001",
            "The event has a sparse temporal/observation record; this warrants review but does not establish a sensor anomaly.",
            "Phase 3 temporal event summaries and cluster nodes", event_detections, event_rows, event_clusters)

    missing_by_hypothesis = {
        "H1_WILDFIRE": ("MISSING-WILDFIRE-GROUND-TRUTH-001", "No verified fire perimeter, field report, or live independent confirmation is supplied."),
        "H2_AGRICULTURAL_BURNING": ("MISSING-AGRICULTURAL-BURN-RECORD-001", "No crop calendar, burn permit, field report, or verified agricultural burn record is supplied."),
        "H3_INDUSTRIAL_HEAT": ("MISSING-INDUSTRIAL-FACILITY-STATUS-001", "No validated industrial-facility inventory, operating status, or facility heat telemetry is supplied."),
        "H4_ISOLATED_ANOMALY": ("MISSING-INDEPENDENT-SENSOR-REVIEW-001", "No independent sensor cross-check or ground inspection is supplied."),
    }
    for hypothesis, (rule, description) in missing_by_hypothesis.items():
        add(hypothesis, "missing", "not_applicable", rule, description,
            "Inspected processed data inventory and project data contracts",
            event_detections, event_rows, event_clusters)

    return [
        HypothesisAssessment(
            event_id=event_id,
            hypothesis_id=hypothesis,
            status=assessment_status(findings[hypothesis]),
            supporting_evidence=tuple(e for e in findings[hypothesis] if e.polarity == "supporting"),
            contradicting_evidence=tuple(e for e in findings[hypothesis] if e.polarity == "contradicting"),
            missing_evidence=tuple(e for e in findings[hypothesis] if e.polarity == "missing"),
        )
        for hypothesis in HYPOTHESES
    ]
