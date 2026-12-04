"""Score Phase 4 evidence and prioritize P01 events for human review."""
from __future__ import annotations

import argparse
import csv
import copy
import hashlib
import json
import math
import os
import sys
import tempfile
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from intelligence.fire.scoring import (  # noqa: E402
    DEFAULT_RULES, HYPOTHESES, assess_hypothesis, completeness_percent,
    prioritize_event, score_ledger, validate_rules_config,
)

P01 = ROOT / "data/03_MODULE_DATA/P01_FIREFINGERPRINT"
PHASE2 = P01 / "experiments/DBSCAN_SENSITIVITY"
PHASE3 = P01 / "experiments/PHASE3_TEMPORAL_PERSISTENCE"
PHASE4 = P01 / "experiments/PHASE4_HYPOTHESIS_INVESTIGATION"
OUTPUT = P01 / "experiments/PHASE5_EXPLAINABLE_SCORING"
NORMALIZED = ROOT / "data/02_PROCESSED_DATA/ORGANIZER/TRACK2_EARTHWATCH/firms_thermal_detections_normalized.csv"


def _read_csv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        headers = list(reader.fieldnames or [])
        if not headers or any(not h for h in headers):
            raise ValueError(f"Missing or invalid CSV header: {path}")
        rows = list(reader)
    return headers, rows


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _atomic_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(name, path)
    except BaseException:
        try:
            os.unlink(name)
        except FileNotFoundError:
            pass
        raise


def _write_csv(path: Path, rows: list[dict[str, Any]], columns: list[str]) -> None:
    if not columns or len(columns) != len(set(columns)):
        raise ValueError(f"Output CSV needs a unique, non-empty schema: {path}")
    from io import StringIO
    buffer = StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=columns, extrasaction="ignore", lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    _atomic_text(path, buffer.getvalue())


def _float(value: Any) -> float | None:
    try:
        if value in (None, ""):
            return None
        result = float(value)
        return result if math.isfinite(result) else None
    except (TypeError, ValueError):
        return None


def _int(row: dict[str, Any], key: str, default: int = 0) -> int:
    value = _float(row.get(key))
    return default if value is None else int(value)


def _utc(value: str) -> pd.Timestamp:
    stamp = pd.to_datetime(value, utc=True, errors="coerce")
    if pd.isna(stamp):
        raise ValueError(f"Invalid UTC timestamp in Phase 3 event: {value!r}")
    return stamp


def _trace(rows: list[dict[str, str]]) -> tuple[str, str]:
    detection_ids = sorted({str(r.get("detection_id", "")) for r in rows if r.get("detection_id")})
    source_rows = sorted({v for r in rows for v in str(r.get("source_row_numbers_all", r.get("source_row_number", ""))).split("|") if v})
    return "|".join(detection_ids), "|".join(source_rows)


def _derived_evidence(event_id: str, hypothesis_id: str, rule_id: str, polarity: str,
                      description: str, source: str, rows: list[dict[str, str]],
                      cluster_ids: list[str], multiplier: float = 1.0,
                      observed_value: Any = "", units: str = "") -> dict[str, Any]:
    det_ids, source_rows = _trace(rows)
    key = "|".join((event_id, hypothesis_id, rule_id, polarity, str(observed_value), det_ids))
    evidence_id = "P05-EV-" + hashlib.sha256(key.encode("utf-8")).hexdigest()[:14]
    return {
        "evidence_id": evidence_id, "event_id": event_id, "hypothesis_id": hypothesis_id,
        "polarity": polarity, "strength": "weak", "rule_id": rule_id,
        "description": description, "source": source,
        "detection_ids": det_ids, "source_row_numbers": source_rows,
        "cluster_ids": "|".join(sorted(set(cluster_ids))),
        "context_feature_id": "", "context_feature_category": "", "context_feature_name": "",
        "distance_km": "", "contribution_multiplier": min(1.0, max(0.0, float(multiplier))),
        "observed_value": observed_value, "units": units,
        "missing_explanation": description if polarity == "missing" else "",
    }


def _input_paths() -> dict[str, Path]:
    return {
        "phase1_normalized_csv": NORMALIZED,
        "phase1_validation_summary": P01 / "firms_thermal_detections_validation_summary.json",
        "phase2_assignments": PHASE2 / "dbscan_assignments.csv",
        "phase2_cluster_summary": PHASE2 / "dbscan_cluster_summary.csv",
        "phase2_experiment_metadata": PHASE2 / "dbscan_experiment_metadata.json",
        "phase2_audit_report": PHASE2 / "QA_VISUALIZATIONS/DBSCAN_PHASE2_QA_AUDIT.md",
        "phase3_events": PHASE3 / "temporal_event_summaries.csv",
        "phase3_nodes": PHASE3 / "temporal_cluster_nodes.csv",
        "phase3_associations": PHASE3 / "temporal_associations.csv",
        "phase3_event_windows": PHASE3 / "temporal_event_windows.csv",
        "phase3_membership": PHASE3 / "temporal_observation_membership.csv",
        "phase3_noise": PHASE3 / "temporal_noise_observations.csv",
        "phase3_report": PHASE3 / "PHASE3_TEMPORAL_PERSISTENCE_REPORT.md",
        "phase3_integrity": PHASE3 / "phase3_input_integrity.json",
        "phase4_assessments": PHASE4 / "event_hypothesis_assessments.csv",
        "phase4_evidence_ledger": PHASE4 / "hypothesis_evidence_traceability.csv",
        "phase4_event_context": PHASE4 / "event_context_summary.csv",
        "phase4_noise": PHASE4 / "unassigned_noise_observations.csv",
        "phase4_rules": PHASE4 / "phase4_investigation_rules.json",
        "phase4_integrity": PHASE4 / "phase4_input_integrity.json",
        "phase4_report": PHASE4 / "PHASE4_HYPOTHESIS_INVESTIGATION_REPORT.md",
        "phase1_organizer_code": ROOT / "intelligence/fire/organizer.py",
        "phase2_clustering_code": ROOT / "intelligence/fire/clustering.py",
        "phase3_temporal_code": ROOT / "intelligence/fire/temporal.py",
        "phase4_investigation_code": ROOT / "intelligence/fire/investigation.py",
    }


def _validate_phase4_inputs(events, assessments, evidence, context, members, noise, rules_json):
    event_ids = {r.get("event_id", "") for r in events}
    if not event_ids or "" in event_ids:
        raise ValueError("Phase 3 events are empty or contain missing event_id")
    if {r.get("event_id", "") for r in context} != event_ids:
        raise ValueError("Phase 4 context summary does not cover the Phase 3 events exactly")
    counts = Counter((r.get("event_id", ""), r.get("hypothesis_id", "")) for r in assessments)
    if len(assessments) != 4 * len(event_ids) or any(counts[(eid, hyp)] != 1 for eid in event_ids for hyp in HYPOTHESES):
        raise ValueError("Phase 4 assessment file must contain exactly four distinct hypotheses per event")
    if any(r.get("event_id") not in event_ids for r in evidence + context + members):
        raise ValueError("Phase 4 or Phase 3 evidence references an unknown event")
    if any(r.get("polarity") not in {"supporting", "contradicting", "missing"} for r in evidence):
        raise ValueError("Phase 4 evidence contains unexpected polarity")
    phase4_integrity = json.loads((PHASE4 / "phase4_input_integrity.json").read_text(encoding="utf-8"))
    if not phase4_integrity.get("all_protected_inputs_unchanged"):
        raise ValueError("Phase 4 input integrity report is not verified")
    if rules_json.get("no_probability_or_ranking") is not True:
        raise ValueError("Phase 4 rules do not carry the expected interpretation safeguards")
    if not noise:
        raise ValueError("Phase 4 noise inventory is empty; verify Phase 3 noise preservation")
    return event_ids


def _event_data(event, nodes, windows, members, associations, cluster_to_event, context, phase4_evidence):
    event_id = event["event_id"]
    event_nodes = [n for n in nodes if n.get("event_id") == event_id]
    event_windows = [w for w in windows if w.get("event_id") == event_id]
    event_members = [r for r in members if r.get("event_id") == event_id]
    event_edges = [a for a in associations if cluster_to_event.get(a.get("from_cluster_id")) == event_id or cluster_to_event.get(a.get("to_cluster_id")) == event_id]
    ctx = context
    start, end = _utc(event["first_observation_utc"]), _utc(event["last_observation_utc"])
    duration_hours = max(0.0, (end - start).total_seconds() / 3600.0)
    window_hours = _float(event_nodes[0].get("temporal_window_hours", 6)) if event_nodes else 6.0
    possible_windows = max(1, int(math.floor(duration_hours / (window_hours or 6.0))) + 1)
    observed_windows = len({n.get("window_id", "") for n in event_nodes if n.get("window_id")})
    temporal_fraction = min(1.0, observed_windows / possible_windows)
    obs_count = len(event_members)
    frps = [_float(r.get("frp_mw")) for r in event_members]
    positive = [v for v in frps if v is not None and v > 0]
    low_conf = sum(str(r.get("confidence_class", "")).lower() == "low" for r in event_members)
    unknown_conf = sum(str(r.get("confidence_class", "")).lower() in ("", "unknown") for r in event_members)
    dup_groups = {r.get("duplicate_group_id") for r in event_members if r.get("duplicate_group_id")}
    duplicates = sum(max(0, _int(r, "duplicate_group_size", 1) - 1) for r in event_members if r.get("duplicate_group_id"))
    uncertain_edges = [a for a in event_edges if a.get("association_type") == "uncertain_association"]
    expansion_windows = [w for w in event_windows if w.get("footprint_trend") == "expansion"]
    unknown_rows = sum(_int(n, "missing_confidence_count") for n in event_nodes)
    metrics = {
        "event_id": event_id,
        "observation_count": obs_count,
        "cluster_node_count": len(event_nodes),
        "distinct_window_count": observed_windows,
        "expected_window_count": possible_windows,
        "duration_hours": round(duration_hours, 4),
        "observation_rate_per_day": round(obs_count / max(duration_hours / 24.0, 1 / 24), 4),
        "positive_frp_count": len(positive),
        "positive_frp_median_mw": float(ctx.get("positive_frp_median_mw") or 0) if ctx.get("positive_frp_median_mw") not in (None, "") else None,
        "positive_frp_max_mw": float(ctx.get("positive_frp_max_mw") or 0) if ctx.get("positive_frp_max_mw") not in (None, "") else None,
        "positive_frp_first_to_last_node_trend": str(ctx.get("positive_frp_first_to_last_node_trend", "unknown")),
        "investigation_required_count": sum(str(r.get("validation_status", "")) == "investigation_required" for r in event_members),
        "unknown_confidence_count": unknown_conf,
        "low_confidence_count": low_conf,
        "missing_frp_count": sum(v is None for v in frps),
        "negative_frp_count": sum(v is not None and v < 0 for v in frps),
        "duplicate_group_count": len(dup_groups),
        "duplicate_extra_source_rows": duplicates,
        "duplicate_payload_conflict_count": sum(str(r.get("duplicate_payload_conflict", "")).lower() in ("true", "1") for r in event_members),
        "footprint_expansion_windows": len(expansion_windows),
        "footprint_contraction_windows": sum(w.get("footprint_trend") == "contraction" for w in event_windows),
        "uncertain_association_count": len(uncertain_edges),
        "uncertain_association_max_gap_hours": max((_float(e.get("elapsed_observation_gap_hours")) or 0 for e in uncertain_edges), default=0),
        "max_cluster_observation_count": max((_int(n, "observation_count") for n in event_nodes), default=0),
        "max_cluster_radius_km": max((_float(n.get("max_distance_from_centroid_km")) or 0 for n in event_nodes), default=0),
    }
    context_specific = {
        "H1_WILDFIRE": any(str(r.get("rule_id", "")).startswith(("CONTEXT-FOREST-", "EONET-CURATED-WILDFIRE-")) for r in phase4_evidence if r.get("event_id") == event_id and r.get("polarity") == "supporting"),
        "H2_AGRICULTURAL_BURNING": any(str(r.get("rule_id", "")).startswith("CONTEXT-AGRICULTURE-") for r in phase4_evidence if r.get("event_id") == event_id and r.get("polarity") == "supporting"),
        "H3_INDUSTRIAL_HEAT": any(str(r.get("rule_id", "")).startswith("CONTEXT-INDUSTRIAL-") for r in phase4_evidence if r.get("event_id") == event_id and r.get("polarity") == "supporting"),
        "H4_ISOLATED_ANOMALY": any(str(r.get("rule_id", "")).startswith("QUALITY-") or str(r.get("rule_id", "")).startswith("ISOLATION-") for r in phase4_evidence if r.get("event_id") == event_id and r.get("polarity") != "missing"),
    }
    event_completeness = {}
    for hypothesis in HYPOTHESES:
        event_completeness[hypothesis] = completeness_percent(
            thermal_fraction=(obs_count - metrics["missing_frp_count"]) / obs_count if obs_count else 0,
            temporal_fraction=temporal_fraction,
            quality_available=bool(event_members) and all("validation_status" in r and "quality_flags" in r for r in event_members),
            hypothesis_context_available=context_specific[hypothesis],
            independent_validation_available=False,
        )
    return metrics, event_nodes, event_members, event_windows, event_edges, event_completeness


def _render_score_matrix(rows: list[dict[str, Any]], path: Path) -> None:
    events = sorted({r["event_id"] for r in rows})
    lookup = {(r["event_id"], r["hypothesis_id"]): r for r in rows}
    colors = {"SUPPORTED_BY_EVIDENCE": "#97d5a0", "WEAK_EVIDENCE": "#f2d27b", "CONFLICTING_EVIDENCE": "#d8a5d8", "CONTRADICTED_BY_EVIDENCE": "#e8a19a", "INSUFFICIENT_EVIDENCE": "#cbd3dc"}
    left, top, cw, ch = 205, 100, 200, 48
    width, height = 1075, max(420, top + len(events) * ch + 65)
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">', '<rect width="100%" height="100%" fill="#fff"/>', '<text x="28" y="32" font-family="sans-serif" font-weight="bold" font-size="20">P01 heuristic evidence scores by event and hypothesis</text>', '<text x="28" y="55" font-family="sans-serif" font-size="12">Points are not probabilities or confirmed wildfire predictions; statuses are independent.</text>']
    for i, hyp in enumerate(HYPOTHESES):
        parts.append(f'<text x="{left+i*cw+cw/2}" y="85" text-anchor="middle" font-family="sans-serif" font-size="12" font-weight="bold">{escape(hyp.replace("_", " "))}</text>')
    for r, event in enumerate(events):
        y = top + r * ch
        parts.append(f'<text x="{left-10}" y="{y+27}" text-anchor="end" font-family="sans-serif" font-size="11">{escape(event)}</text>')
        for c, hyp in enumerate(HYPOTHESES):
            row = lookup[(event, hyp)]; score = row.get("net_heuristic_score_0_100")
            label = "INSUFFICIENT" if score in (None, "") else f"{float(score):.1f} / {row['assessment_status'].replace('_BY_EVIDENCE','').replace('_EVIDENCE','')}"
            x = left + c * cw
            parts.append(f'<rect x="{x+3}" y="{y+3}" width="{cw-6}" height="{ch-6}" rx="4" fill="{colors[row["assessment_status"]]}" stroke="#667"/><text x="{x+cw/2}" y="{y+27}" text-anchor="middle" font-family="sans-serif" font-size="10">{escape(label)}</text>')
    parts.extend(['<text x="28" y="' + str(height-23) + '" font-family="sans-serif" font-size="11">Evidence completeness and uncertainty are reported separately and do not convert these points into likelihood.</text>', '</svg>'])
    _atomic_text(path, "\n".join(parts))


def _render_priority(rows: list[dict[str, Any]], path: Path) -> None:
    colors = {"quality_review_component": "#7652a3", "missing_context_component": "#73899a", "conflicting_evidence_component": "#c66b4b", "footprint_dynamics_component": "#4d8c75", "uncertain_association_component": "#d1a642", "conditional_frp_component": "#487aa8"}
    components = list(colors)
    events = sorted(rows, key=lambda r: r["event_id"])
    left, top, width, bar_scale, height = 245, 86, 650, 5.7, max(280, 95 + 55*len(events))
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="1050" height="{height}" viewBox="0 0 1050 {height}">', '<rect width="100%" height="100%" fill="#fff"/>', '<text x="28" y="32" font-family="sans-serif" font-size="20" font-weight="bold">Investigation priority components</text>', '<text x="28" y="55" font-family="sans-serif" font-size="12">Human-review information priority, not fire severity; FRP is conditional and capped at five points.</text>']
    for i, row in enumerate(events):
        y = top + i * 55
        parts.append(f'<text x="{left-12}" y="{y+20}" text-anchor="end" font-family="sans-serif" font-size="11">{escape(row["event_id"])}</text>')
        x = left
        for key in components:
            value = float(row.get(key, 0) or 0)
            w = value * bar_scale
            if w:
                parts.append(f'<rect x="{x:.1f}" y="{y+5}" width="{w:.1f}" height="20" fill="{colors[key]}"><title>{key}: {value:.2f}</title></rect>')
                x += w
        parts.append(f'<text x="{min(1000,x+8):.1f}" y="{y+20}" font-family="sans-serif" font-size="11">{float(row["priority_score_0_100"]):.1f} {escape(row["priority_category"])}</text>')
    legend_y = height - 28
    for i, key in enumerate(components):
        x = 28 + i * 164
        parts.append(f'<rect x="{x}" y="{legend_y-10}" width="10" height="10" fill="{colors[key]}"/><text x="{x+14}" y="{legend_y}" font-family="sans-serif" font-size="9">{escape(key.replace("_component", ""))}</text>')
    parts.append('</svg>')
    _atomic_text(path, "\n".join(parts))


def _report(scores, priorities, context, integrity, noise_count, obs_count, ledger_count, rules):
    by_event = defaultdict(dict)
    for row in scores:
        by_event[row["event_id"]][row["hypothesis_id"]] = row
    lines = [
        "# Phase 5 Explainable Scoring and Event Prioritization", "",
        "## Run summary", "",
        f"- Events processed: {len(by_event)}.",
        f"- Event/hypothesis assessments: {len(scores)} (four independent assessments per event).",
        f"- Contribution ledger rows, including missing evidence: {ledger_count}.",
        f"- Event observations retained with full detection/source/duplicate traceability: {obs_count}.",
        f"- Unassigned Phase 4 noise observations preserved: {noise_count}.",
        f"- Original Phase 1–4 inputs matched their before-run SHA-256 snapshots: {integrity['all_original_inputs_unchanged']}.",
        "", "Scores are experimental heuristic evidence points. They are not probabilities, calibrated confidence, wildfire predictions, or fire-risk estimates. An investigation-priority score is for human review and is not fire severity.",
        "", "## Scoring formula", "",
        "Each evidence row gets a configured base weight multiplied by its configured source-reliability factor and a bounded measurement multiplier. Supporting contributions are positive; contradicting contributions are reported separately as positive magnitudes and reduce the net score. Missing evidence contributes zero points and is represented in completeness and uncertainty instead.",
        "Evidence rows are grouped by event, hypothesis, evidence family, and direction. Within each family, contributions are proportionally scaled if their sum exceeds that family cap; every single row is capped before grouping. This limits correlated FRP/persistence, repeated nearby features, and repeated quality flags from dominating a result.",
        "`support_score_0_100` is the capped sum of supporting contributions. `contradicting_contribution_0_100` is the capped magnitude opposing the hypothesis. `net_heuristic_score_0_100 = max(0, support - contradiction)`. The family weights, reliability values, score thresholds, and priority thresholds are listed in `phase5_scoring_rules.json`.",
        "Evidence completeness is the mean of five information domains: thermal measurement coverage, temporal-window coverage, quality review availability, hypothesis-specific mapped/context evidence availability, and independent validation availability. It is descriptive and is not subtracted from the score. Missing map matches remain unknown.",
        "Evidence quality is the contribution-weighted mean of configured source reliability values. The uncertainty index combines unobserved information domains with support/contradiction balance. These are heuristic diagnostics, not calibrated uncertainty probabilities.",
        "", "## Event scores and priority", "",
        "| Event | H1 score/status | H2 score/status | H3 score/status | H4 score/status | Investigation priority |",
        "|---|---|---|---|---|---|",
    ]
    pmap = {p["event_id"]: p for p in priorities}
    for event in sorted(by_event):
        cells = []
        for hyp in HYPOTHESES:
            row = by_event[event][hyp]
            val = row["net_heuristic_score_0_100"]
            cells.append("insufficient" if val in (None, "") else f"{float(val):.1f} / {row['assessment_status']}")
        p = pmap[event]
        lines.append(f"| {event} | {cells[0]} | {cells[1]} | {cells[2]} | {cells[3]} | {p['priority_score_0_100']} / {p['priority_category']} |")
    priority_counts = Counter(p["priority_category"] for p in priorities)
    lines.extend([
        "", "Priority is composed from normalized data-quality burden (maximum component 30), event-specific missing mapped-context information (15), conflicting evidence (30), footprint expansion (15), uncertain associations (10), and conditional FRP context (5). The FRP component is enabled only alongside a separate quality or expansion indicator. Thresholds are demonstrator defaults, not empirically calibrated.",
        "", "## Data and integrity", "",
        f"Input integrity verification: **{integrity['all_original_inputs_unchanged']}**. The runner hashes normalized observations, Phase 2 assignments/cluster outputs, Phase 3 event/node/association/membership/noise outputs, Phase 4 assessments/evidence/context/noise outputs, reports/configuration, and relevant P01 implementation files before and after the run. See `phase5_input_integrity.json`.",
        "Phase 4 assessment rows and evidence were consumed directly. Phase 3 event durations, windows, association certainty, footprint trends, and member observations supplied additional temporal/traceability metrics. Phase 1 normalized records were cross-checked by `(detection_id, source_row_number)`. Confidence remains ordinal and is not interpreted as probability.",
        "All 3,003 noise observations remain in `unassigned_noise_observations.csv`; they are not attached to Phase 3 events. Event-member observations are preserved in `event_observation_traceability.csv`, including quality flags and duplicate source-row metadata. Duplicate payloads remain one canonical event observation and are not double-weighted.",
        "Geofabrik/EONET context reliability inherits Phase 4 limitations: OSM feature presence is contextual, missing mapped features are unknown, and EONET-like entries are curated/simulated rather than live or independent. No unsupported spatial absence was used as contradictory evidence.",
        "", "## Actual priority categories", "",
        "| Category | Event count |", "|---|---:|",
    ])
    for category in ("HIGH_PRIORITY", "MEDIUM_PRIORITY", "LOW_PRIORITY", "INSUFFICIENT_INFORMATION"):
        lines.append(f"| {category} | {priority_counts.get(category, 0)} |")
    lines.extend([
        "", "## Limitations and integration", "",
        "- Weights and reliability multipliers are transparent demonstrator choices; no calibration dataset or expert-elicited validation set was available.",
        "- The seven-event organizer dataset is simulated/demo data; results should not be operationalized.",
        "- Evidence families reduce double counting but cannot remove all dependence among upstream measurements.",
        "- A numerical score does not select a winning hypothesis. Multiple hypotheses may remain supported, weak, conflicting, contradicted, or insufficient.",
        "- Priority categories identify human-review order only and must not be presented as incident severity, fire spread risk, or confirmed wildfire status.",
        "- P02/P03 consumers should use scores with the evidence IDs, rule IDs, completeness, and limitations; do not treat the score as a probability.",
        "", "## Outputs", "",
        "- `event_hypothesis_scores.csv` — one hypothesis assessment per event with support, contradiction, net points, completeness, quality, uncertainty, and the Phase 4 status.",
        "- `event_investigation_priorities.csv` — seven separate human-review priority assessments and component explanations.",
        "- `evidence_contribution_ledger.csv` — rule-level traceability and capped numerical contributions.",
        "- `event_scoring_context.csv` — temporal, FRP, quality, duplicate, and footprint summary measures used by Phase 5.",
        "- `event_observation_traceability.csv` and `unassigned_noise_observations.csv` — preserved observations and source/duplicate links.",
        "- `phase5_scoring_rules.json` and `phase5_input_integrity.json`.",
        "- `phase5_hypothesis_score_matrix.svg` and `phase5_priority_components.svg`.",
        "- `PHASE5_EXPLAINABLE_SCORING_REPORT.md`.",
    ])
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=OUTPUT)
    parser.add_argument("--rules-json", type=Path, help="Optional editable Phase 5 scoring rules JSON")
    if any(arg == "--help" for arg in sys.argv[1:]):
        parser.parse_args(); return 0
    args = parser.parse_args()
    paths = _input_paths()
    absent = [str(p) for p in paths.values() if not p.is_file()]
    if absent:
        parser.error("Missing existing Phase 1–4 inputs: " + ", ".join(absent))
    if args.output_dir.exists() and any(args.output_dir.iterdir()):
        parser.error(f"Refusing to overwrite existing Phase 5 files: {args.output_dir}")
    scoring_rules = validate_rules_config(json.loads(args.rules_json.read_text(encoding="utf-8")) if args.rules_json else copy.deepcopy(DEFAULT_RULES))
    before = {name: _sha256(path) for name, path in paths.items()}

    _, normalized = _read_csv(paths["phase1_normalized_csv"])
    _, events = _read_csv(paths["phase3_events"])
    _, nodes = _read_csv(paths["phase3_nodes"])
    _, associations = _read_csv(paths["phase3_associations"])
    _, windows = _read_csv(paths["phase3_event_windows"])
    _, members = _read_csv(paths["phase3_membership"])
    _, phase3_noise = _read_csv(paths["phase3_noise"])
    _, phase4_assessments = _read_csv(paths["phase4_assessments"])
    _, phase4_evidence = _read_csv(paths["phase4_evidence_ledger"])
    _, contexts = _read_csv(paths["phase4_event_context"])
    noise_headers, noise = _read_csv(paths["phase4_noise"])
    phase4_rules = json.loads(paths["phase4_rules"].read_text(encoding="utf-8"))
    event_ids = _validate_phase4_inputs(events, phase4_assessments, phase4_evidence, contexts, members, noise, phase4_rules)
    if len(phase3_noise) != len(noise):
        raise ValueError("Phase 3 and Phase 4 noise inventories differ in row count")
    phase3_noise_keys = {(r.get("detection_id", ""), r.get("source_row_number", "")) for r in phase3_noise}
    phase4_noise_keys = {(r.get("detection_id", ""), r.get("source_row_number", "")) for r in noise}
    if phase3_noise_keys != phase4_noise_keys:
        raise ValueError("Phase 4 noise inventory does not preserve Phase 3 noise identities/source rows")
    normalized_pairs = {(r.get("detection_id", ""), r.get("source_row_number", "")) for r in normalized}
    all_event_noise = members + noise
    for row in all_event_noise:
        pair = (row.get("detection_id", ""), row.get("source_row_number", ""))
        if pair not in normalized_pairs:
            raise ValueError(f"Source traceability mismatch for normalized detection row: {pair!r}")

    phase2_integrity = json.loads(paths["phase3_integrity"].read_text(encoding="utf-8"))
    closeout = json.loads((PHASE2 / "QA_VISUALIZATIONS/original_artifact_hashes_closeout.json").read_text(encoding="utf-8"))["sha256"]
    closeout_keys = {
        "phase1_normalized_csv": "data\\02_PROCESSED_DATA\\ORGANIZER\\TRACK2_EARTHWATCH\\firms_thermal_detections_normalized.csv",
        "phase2_assignments": "data\\03_MODULE_DATA\\P01_FIREFINGERPRINT\\experiments\\DBSCAN_SENSITIVITY\\dbscan_assignments.csv",
        "phase2_cluster_summary": "data\\03_MODULE_DATA\\P01_FIREFINGERPRINT\\experiments\\DBSCAN_SENSITIVITY\\dbscan_cluster_summary.csv",
        "phase2_experiment_metadata": "data\\03_MODULE_DATA\\P01_FIREFINGERPRINT\\experiments\\DBSCAN_SENSITIVITY\\dbscan_experiment_metadata.json",
    }
    matches_closeout = {name: before[name] == closeout.get(key) for name, key in closeout_keys.items()}
    if not phase2_integrity.get("all_protected_inputs_unchanged") or not all(matches_closeout.values()):
        raise ValueError("Phase 1/2 input SHA-256 does not match the approved close-out digest")

    nodes_by_event: dict[str, list[dict[str, str]]] = defaultdict(list)
    members_by_event: dict[str, list[dict[str, str]]] = defaultdict(list)
    windows_by_event: dict[str, list[dict[str, str]]] = defaultdict(list)
    cluster_to_event = {}
    for row in nodes:
        nodes_by_event[row["event_id"]].append(row); cluster_to_event[row["cluster_id"]] = row["event_id"]
    for row in members: members_by_event[row["event_id"]].append(row)
    for row in windows: windows_by_event[row["event_id"]].append(row)
    context_by_event = {r["event_id"]: r for r in contexts}
    p4_evidence_by_event: dict[str, list[dict[str, str]]] = defaultdict(list)
    for row in phase4_evidence: p4_evidence_by_event[row["event_id"]].append(row)
    phase4_status_by_pair = {(r["event_id"], r["hypothesis_id"]): r for r in phase4_assessments}

    extended_metrics = {}
    completeness_by_event_hyp = {}
    enriched_context_rows = []
    for event in events:
        eid = event["event_id"]
        m, enodes, emembers, ewins, eedges, completeness_map = _event_data(
            event, nodes, windows, members, associations, cluster_to_event,
            context_by_event[eid], phase4_evidence,
        )
        extended_metrics[eid] = m
        for hyp in HYPOTHESES: completeness_by_event_hyp[(eid, hyp)] = completeness_map[hyp]
        enriched_context_rows.append({
            **context_by_event[eid],
            "event_duration_hours": m["duration_hours"],
            "observation_rate_per_day": m["observation_rate_per_day"],
            "distinct_observed_windows": m["distinct_window_count"],
            "expected_windows_in_event_span": m["expected_window_count"],
            "temporal_window_coverage_percent": round(100 * min(1, m["distinct_window_count"] / max(1, m["expected_window_count"])), 2),
            "uncertain_association_count": m["uncertain_association_count"],
            "uncertain_association_max_gap_hours": m["uncertain_association_max_gap_hours"],
            "max_cluster_observation_count": m["max_cluster_observation_count"],
            "max_cluster_radius_km": m["max_cluster_radius_km"],
            "low_confidence_count": m["low_confidence_count"],
            "duplicate_extra_source_rows": m["duplicate_extra_source_rows"],
        })

    ledger_inputs = [dict(row) for row in phase4_evidence]
    for event in events:
        eid = event["event_id"]
        m = extended_metrics[eid]
        event_members = members_by_event[eid]
        ids, source_rows = _trace(event_members)
        event_clusters = [n["cluster_id"] for n in nodes_by_event[eid]]
        positive_rows = [r for r in event_members if (_float(r.get("frp_mw")) or 0) > 0]
        trend = m["positive_frp_first_to_last_node_trend"]
        for hyp in HYPOTHESES[:3]:
            if m["positive_frp_median_mw"] is not None:
                reference = float(scoring_rules["scoring"]["frp_reference_mw"])
                ratio = min(1.0, max(0.0, m["positive_frp_median_mw"] / reference))
                ledger_inputs.append(_derived_evidence(eid, hyp, "P5-FRP-INTENSITY-001", "supporting",
                    f"Positive FRP median is {m['positive_frp_median_mw']:.4g} MW; bounded against a configurable reference of {reference:g} MW. This contextualizes intensity and is not a calibrated fire threshold.",
                    "Phase 1 normalized FRP values retained in Phase 3 event membership", positive_rows, event_clusters, ratio,
                    m["positive_frp_median_mw"], "MW"))
            if trend:
                trend_multiplier = 0.5 if trend in {"increasing", "decreasing"} else 0.25 if trend == "stable" else 0.0
                ledger_inputs.append(_derived_evidence(eid, hyp, "P5-FRP-TREND-001", "supporting",
                    f"Positive FRP first-to-last node trend is {trend}; this describes thermal change and is not hypothesis-specific.",
                    "Phase 4 event context summary derived from Phase 3 members", event_members, event_clusters,
                    trend_multiplier, trend, "direction"))
            rate = m["observation_rate_per_day"]
            ledger_inputs.append(_derived_evidence(eid, hyp, "P5-OBSERVATION-FREQUENCY-001", "supporting",
                f"Observed {rate:.4g} canonical observations per event day; frequency is descriptive and shares a cap with related thermal evidence.",
                "Phase 3 event membership and UTC event duration", event_members, event_clusters,
                min(1.0, rate / 500.0), rate, "observations/day"))
            if m["footprint_expansion_windows"]:
                expanding_clusters = {w["cluster_id"] for w in windows_by_event[eid] if w.get("footprint_trend") == "expansion"}
                expanding_members = [r for r in event_members if r.get("cluster_id") in expanding_clusters]
                ledger_inputs.append(_derived_evidence(eid, hyp, "P5-FOOTPRINT-CHANGE-001", "supporting",
                    f"Approximate event footprint expanded in {m['footprint_expansion_windows']} observed event windows. Expansion is not cause-specific.",
                    "Phase 3 event-window approximate footprint trend", expanding_members, sorted(expanding_clusters),
                    min(1.0, m["footprint_expansion_windows"] / 5.0), m["footprint_expansion_windows"], "windows"))
        if m["footprint_expansion_windows"]:
            expanding_clusters = {w["cluster_id"] for w in windows_by_event[eid] if w.get("footprint_trend") == "expansion"}
            expanding_members = [r for r in event_members if r.get("cluster_id") in expanding_clusters]
            ledger_inputs.append(_derived_evidence(eid, "H4_ISOLATED_ANOMALY", "P5-FOOTPRINT-CHANGE-001", "contradicting",
                f"Approximate event footprint expanded in {m['footprint_expansion_windows']} windows, which weighs against a strictly isolated observation pattern.",
                "Phase 3 event-window approximate footprint trend", expanding_members, sorted(expanding_clusters),
                min(1.0, m["footprint_expansion_windows"] / 5.0), m["footprint_expansion_windows"], "windows"))
        if m["uncertain_association_count"]:
            uncertain_edges = [a for a in associations if a.get("association_type") == "uncertain_association" and (cluster_to_event.get(a.get("from_cluster_id")) == eid or cluster_to_event.get(a.get("to_cluster_id")) == eid)]
            endpoints = {cid for a in uncertain_edges for cid in (a.get("from_cluster_id", ""), a.get("to_cluster_id", ""))}
            affected_members = [r for r in event_members if r.get("cluster_id") in endpoints]
            ledger_inputs.append(_derived_evidence(eid, "H4_ISOLATED_ANOMALY", "P5-UNCERTAIN-ASSOCIATION-001", "supporting",
                f"{m['uncertain_association_count']} Phase 3 links are marked uncertain; this increases follow-up uncertainty but is not proof of an anomaly.",
                "Phase 3 temporal association table", affected_members, sorted(endpoints),
                min(1.0, m["uncertain_association_count"] / 3.0), m["uncertain_association_count"], "links"))
        if m["missing_frp_count"]:
            missing_rows = [r for r in event_members if _float(r.get("frp_mw")) is None]
            for hyp in HYPOTHESES:
                ledger_inputs.append(_derived_evidence(eid, hyp, "P5-MISSING-FRP-001", "missing",
                    f"{m['missing_frp_count']} event observations have missing FRP. Missing intensity is unknown, not zero.",
                    "Phase 1 normalized FRP field retained in Phase 3 observation membership", missing_rows, event_clusters,
                    0.0, m["missing_frp_count"], "observations"))

    ledger = score_ledger(ledger_inputs, scoring_rules)
    scores = []
    for eid in sorted(event_ids):
        for hyp in HYPOTHESES:
            completeness = completeness_by_event_hyp[(eid, hyp)]
            result = assess_hypothesis(eid, hyp, ledger, completeness, scoring_rules)
            prior = phase4_status_by_pair[(eid, hyp)]
            result["phase4_assessment_status"] = prior["status"]
            result["phase4_supporting_evidence_count"] = _int(prior, "supporting_evidence_count")
            result["phase4_contradicting_evidence_count"] = _int(prior, "contradicting_evidence_count")
            result["phase4_missing_evidence_count"] = _int(prior, "missing_evidence_count")
            scores.append(result)

    priorities = []
    for event in events:
        eid = event["event_id"]
        m = extended_metrics[eid]
        event_scores = [r for r in scores if r["event_id"] == eid]
        mapped_missing = {r["rule_id"] for r in p4_evidence_by_event[eid] if r.get("polarity") == "missing" and str(r.get("rule_id", "")).startswith("MISSING-MAPPED-")}
        avg_completeness = sum(completeness_by_event_hyp[(eid, h)] for h in HYPOTHESES) / len(HYPOTHESES)
        priority = prioritize_event(m, event_scores, missing_specific_context_count=len(mapped_missing),
                                   uncertain_association_count=m["uncertain_association_count"],
                                   completeness_percent_value=avg_completeness, rules=scoring_rules)
        trigger_ids = sorted({r.get("evidence_id", "") for r in ledger if r.get("event_id") == eid and r.get("evidence_id") and (r.get("rule_id", "").startswith(("QUALITY-", "ISOLATION-", "P5-FOOTPRINT", "P5-UNCERTAIN")) or r.get("polarity") == "missing")})
        priorities.append({
            "event_id": eid, **priority,
            "observation_count": m["observation_count"], "duration_hours": m["duration_hours"],
            "investigation_required_count": m["investigation_required_count"], "missing_frp_count": m["missing_frp_count"],
            "footprint_expansion_windows": m["footprint_expansion_windows"], "uncertain_association_count": m["uncertain_association_count"],
            "priority_trigger_evidence_ids": "|".join(trigger_ids),
            "priority_reason": "|".join([key for key, value in priority.items() if key.endswith("_component") and float(value or 0) > 0]),
        })

    output = args.output_dir
    output.mkdir(parents=True, exist_ok=True)
    # Use a unique Phase 5 schema; Phase 4 noise has a duplicated event_id heading.
    dedup_noise_headers = list(dict.fromkeys(noise_headers))
    noise_output = [{**row, "phase5_disposition": "retained_unassigned_noise_no_phase3_event_link"} for row in noise]
    observation_output = [{**row, "phase5_disposition": "scored_event_member_traceability_preserved"} for row in members]
    score_columns = list(scores[0].keys()) if scores else ["event_id", "hypothesis_id", "assessment_status"]
    priority_columns = list(priorities[0].keys()) if priorities else ["event_id", "priority_score_0_100", "priority_category"]
    ledger_columns = list(ledger[0].keys()) if ledger else ["evidence_id", "event_id", "hypothesis_id", "rule_id", "polarity", "score_contribution"]
    _write_csv(output / "event_hypothesis_scores.csv", scores, score_columns)
    _write_csv(output / "event_investigation_priorities.csv", priorities, priority_columns)
    _write_csv(output / "evidence_contribution_ledger.csv", ledger, ledger_columns)
    _write_csv(output / "event_scoring_context.csv", enriched_context_rows, list(enriched_context_rows[0].keys()))
    _write_csv(output / "event_observation_traceability.csv", observation_output, list(dict.fromkeys(list(members[0].keys()) + ["phase5_disposition"])))
    _write_csv(output / "unassigned_noise_observations.csv", noise_output, list(dict.fromkeys(dedup_noise_headers + ["phase5_disposition"])))

    rules_output = copy.deepcopy(scoring_rules)
    rules_output["hypotheses"] = list(HYPOTHESES)
    rules_output["assessment_statuses"] = ["SUPPORTED_BY_EVIDENCE", "WEAK_EVIDENCE", "CONFLICTING_EVIDENCE", "CONTRADICTED_BY_EVIDENCE", "INSUFFICIENT_EVIDENCE"]
    rules_output["priority_categories"] = ["HIGH_PRIORITY", "MEDIUM_PRIORITY", "LOW_PRIORITY", "INSUFFICIENT_INFORMATION"]
    _atomic_text(output / "phase5_scoring_rules.json", json.dumps(rules_output, indent=2, ensure_ascii=False) + "\n")
    _render_score_matrix(scores, output / "phase5_hypothesis_score_matrix.svg")
    _render_priority(priorities, output / "phase5_priority_components.svg")

    after = {name: _sha256(path) for name, path in paths.items()}
    unchanged = before == after
    integrity = {
        "sha256_before": before, "sha256_after": after,
        "unchanged_during_phase5_run": unchanged,
        "phase2_matches_approved_closeout": matches_closeout,
        "phase4_upstream_integrity_verified": bool(phase2_integrity.get("all_protected_inputs_unchanged")),
        "all_original_inputs_unchanged": unchanged and all(matches_closeout.values()),
        "phase3_events_processed": len(event_ids), "phase4_assessments_read": len(phase4_assessments),
        "phase4_evidence_rows_read": len(phase4_evidence),
        "phase3_member_rows_read": len(members), "phase4_noise_rows_read": len(noise),
    }
    if not integrity["all_original_inputs_unchanged"]:
        raise RuntimeError("An original Phase 1–4 input changed during execution or failed the approved digest check")
    _atomic_text(output / "phase5_input_integrity.json", json.dumps(integrity, indent=2, ensure_ascii=False) + "\n")
    report = _report(scores, priorities, enriched_context_rows, integrity, len(noise), len(members), len(ledger), rules_output)
    _atomic_text(output / "PHASE5_EXPLAINABLE_SCORING_REPORT.md", report)
    validate_outputs(output, len(event_ids), len(noise), len(members), ledger)
    print(json.dumps({
        "output_dir": str(output), "events": len(event_ids), "hypothesis_assessments": len(scores),
        "evidence_contribution_rows": len(ledger), "event_member_rows": len(members),
        "noise_rows_retained": len(noise), "priority_categories": dict(Counter(p["priority_category"] for p in priorities)),
        "inputs_unchanged": integrity["all_original_inputs_unchanged"],
    }, indent=2))
    return 0


def validate_outputs(output: Path, event_count: int, noise_count: int, member_count: int, ledger_rows: list[dict[str, Any]]) -> None:
    import xml.etree.ElementTree as ET
    expected = {
        "event_hypothesis_scores.csv": event_count * len(HYPOTHESES),
        "event_investigation_priorities.csv": event_count,
        "event_scoring_context.csv": event_count,
        "event_observation_traceability.csv": member_count,
        "unassigned_noise_observations.csv": noise_count,
        "evidence_contribution_ledger.csv": len(ledger_rows),
    }
    for name, count in expected.items():
        headers, rows = _read_csv(output / name)
        if len(headers) != len(set(headers)) or len(rows) != count or (output / name).stat().st_size == 0:
            raise RuntimeError(f"CSV validation failed for {name}: rows={len(rows)} expected={count}")
    scores_headers, scores = _read_csv(output / "event_hypothesis_scores.csv")
    by_event = Counter(row["event_id"] for row in scores)
    if any(count != 4 for count in by_event.values()):
        raise RuntimeError("At least one event is missing a hypothesis assessment")
    ledger = _read_csv(output / "evidence_contribution_ledger.csv")[1]
    for row in ledger:
        if float(row.get("score_contribution") or 0) != 0 and not (row.get("detection_ids") or row.get("context_feature_id") or row.get("cluster_ids")):
            raise RuntimeError(f"Untraceable contribution {row.get('evidence_id')}")
    for name in ("phase5_scoring_rules.json", "phase5_input_integrity.json"):
        if not json.loads((output / name).read_text(encoding="utf-8")):
            raise RuntimeError(f"Invalid JSON output: {name}")
    for name in ("phase5_hypothesis_score_matrix.svg", "phase5_priority_components.svg"):
        root = ET.parse(output / name).getroot()
        if not root.tag.endswith("svg") or not list(root):
            raise RuntimeError(f"Invalid SVG: {name}")
    if (output / "PHASE5_EXPLAINABLE_SCORING_REPORT.md").stat().st_size < 500:
        raise RuntimeError("Phase 5 report is empty or unexpectedly short")


if __name__ == "__main__":
    raise SystemExit(main())
