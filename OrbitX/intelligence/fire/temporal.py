"""Temporal association of existing P01 DBSCAN clusters.

Cluster IDs are local to one DBSCAN window. This module assigns temporal event
IDs only after explicit spatial and temporal association; it never claims that
an associated thermal signal is a confirmed wildfire.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import math
from typing import Any, Iterable

EARTH_RADIUS_KM = 6371.0088


@dataclass(frozen=True, slots=True)
class TemporalConfig:
    max_association_gap_hours: float = 48.0
    max_centroid_distance_km: float = 15.0
    max_footprint_gap_km: float = 8.0
    confirmed_max_observation_gap_hours: float = 12.0
    expansion_tolerance_km2: float = 1.0

    def __post_init__(self) -> None:
        if any(value < 0 for value in (
            self.max_association_gap_hours, self.max_centroid_distance_km,
            self.max_footprint_gap_km, self.confirmed_max_observation_gap_hours,
            self.expansion_tolerance_km2,
        )):
            raise ValueError("Temporal thresholds must be non-negative")


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance on a spherical Earth, with stable clamping."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(min(1.0, max(0.0, a))))


def _utc(value: Any) -> datetime:
    text = str(value).strip().replace("Z", "+00:00")
    parsed = datetime.fromisoformat(text)
    if parsed.tzinfo is None:
        raise ValueError(f"Timestamp must include a UTC offset: {value!r}")
    return parsed.astimezone(timezone.utc)


def _number(row: dict[str, Any], key: str) -> float:
    value = row.get(key)
    if value in (None, ""):
        return 0.0
    return float(value)


def _radius_km(row: dict[str, Any]) -> float:
    radius = row.get("max_distance_from_centroid_km")
    if radius not in (None, ""):
        return max(0.0, float(radius))
    return 0.0


def associate_clusters(
    clusters: Iterable[dict[str, Any]], config: TemporalConfig | None = None
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Return augmented nodes, explicit association edges and event summaries.

    Candidate associations are considered only between distinct window nodes
    with positive chronological separation. Connected components are temporal
    event candidates; a DBSCAN cluster ID alone never determines identity.
    """
    cfg = config or TemporalConfig()
    nodes = [dict(c) for c in clusters]
    for i, node in enumerate(nodes):
        node["_time"] = _utc(node["first_observation_utc"] or node["window_start_utc"])
        node["_last"] = _utc(node["last_observation_utc"] or node["window_end_utc"])
        node["_index"] = i
        node["_lat"] = _number(node, "centroid_latitude")
        node["_lon"] = _number(node, "centroid_longitude")
    ordered = sorted(nodes, key=lambda n: (n["_time"], str(n.get("cluster_id", ""))))
    edges: list[dict[str, Any]] = []
    outdegree: dict[int, int] = {}
    indegree: dict[int, int] = {}
    by_window: dict[str, list[dict[str, Any]]] = {}
    for node in ordered:
        by_window.setdefault(str(node.get("window_id", "")), []).append(node)
    window_groups = sorted(
        by_window.values(), key=lambda group: min(node["_time"] for node in group)
    )
    # Compare each occupied UTC bin only with its next occupied bin. If bins
    # between them are empty, the resulting elapsed gap remains explicit.
    for left_group, right_group in zip(window_groups, window_groups[1:]):
        for left in left_group:
            for right in right_group:
                if right["_time"] <= left["_time"]:
                    continue
                gap_hours = (right["_time"] - left["_last"]).total_seconds() / 3600
                if gap_hours < 0:
                    gap_hours = 0.0
                if gap_hours > cfg.max_association_gap_hours:
                    continue
                distance = haversine_km(left["_lat"], left["_lon"], right["_lat"], right["_lon"])
                footprint_gap = max(0.0, distance - _radius_km(left) - _radius_km(right))
                if distance > cfg.max_centroid_distance_km or footprint_gap > cfg.max_footprint_gap_km:
                    continue
                continuity = (
                    gap_hours <= cfg.confirmed_max_observation_gap_hours
                    and footprint_gap <= 0.05
                    and int(left.get("investigation_required_count", 0) or 0) == 0
                    and int(right.get("investigation_required_count", 0) or 0) == 0
                )
                edges.append({
                    "from_cluster_id": left.get("cluster_id", ""),
                    "to_cluster_id": right.get("cluster_id", ""),
                    "from_window_id": left.get("window_id", ""),
                    "to_window_id": right.get("window_id", ""),
                    "elapsed_observation_gap_hours": round(gap_hours, 6),
                    "centroid_distance_km": round(distance, 6),
                    "estimated_footprint_gap_km": round(footprint_gap, 6),
                    "association_type": "confirmed_observation_continuity" if continuity else "uncertain_association",
                    "interpretation": "thermal observation continuity; not confirmation of wildfire activity",
                    "_source": left["_index"], "_target": right["_index"],
                })
                outdegree[left["_index"]] = outdegree.get(left["_index"], 0) + 1
                indegree[right["_index"]] = indegree.get(right["_index"], 0) + 1

    parent = list(range(len(nodes)))
    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)
    for edge in edges:
        union(edge["_source"], edge["_target"])

    members: dict[int, list[dict[str, Any]]] = {}
    for node in nodes:
        members.setdefault(find(node["_index"]), []).append(node)
    components = sorted(members.values(), key=lambda group: min(n["_time"] for n in group))
    event_for: dict[int, str] = {}
    summaries: list[dict[str, Any]] = []
    for event_number, group in enumerate(components, 1):
        event_id = f"P01-TEMP-{event_number:05d}"
        for node in group:
            event_for[node["_index"]] = event_id
        ordered_group = sorted(group, key=lambda n: n["_time"])
        areas = [_bbox_area_km2(n) for n in ordered_group]
        transitions = []
        for before, after in zip(areas, areas[1:]):
            delta = after - before
            transitions.append("expansion" if delta > cfg.expansion_tolerance_km2 else
                               "contraction" if delta < -cfg.expansion_tolerance_km2 else "stable")
        summaries.append({
            "event_id": event_id,
            "first_observation_utc": min(n["_time"] for n in group).isoformat().replace("+00:00", "Z"),
            "last_observation_utc": max(n["_last"] for n in group).isoformat().replace("+00:00", "Z"),
            "cluster_node_count": len(group),
            "observation_count": sum(int(n.get("observation_count", 0) or 0) for n in group),
            "investigation_required_observation_count": sum(int(n.get("investigation_required_count", 0) or 0) for n in group),
            "split_detected": any(outdegree.get(n["_index"], 0) > 1 for n in group),
            "merge_detected": any(indegree.get(n["_index"], 0) > 1 for n in group),
            "footprint_changes": "|".join(transitions),
            "end_interpretation": "not reobserved within available observation horizon; disappearance does not establish extinction",
            "event_interpretation": "associated thermal observations; not confirmed wildfire activity",
        })
    for node in nodes:
        node["event_id"] = event_for[node["_index"]]
        node["event_node_role"] = (
            "newly_observed_activity" if not any(e["_target"] == node["_index"] for e in edges)
            else "associated_activity"
        )
        node["split_outdegree"] = outdegree.get(node["_index"], 0)
        node["merge_indegree"] = indegree.get(node["_index"], 0)
        node["approximate_footprint_area_km2"] = round(_bbox_area_km2(node), 6)
        for key in ("_time", "_last", "_index", "_lat", "_lon"):
            node.pop(key, None)
    for edge in edges:
        edge.pop("_source", None)
        edge.pop("_target", None)
    return nodes, edges, summaries


def _bbox_area_km2(row: dict[str, Any]) -> float:
    lat0 = (_number(row, "bbox_min_latitude") + _number(row, "bbox_max_latitude")) / 2
    width = haversine_km(lat0, _number(row, "bbox_min_longitude"), lat0, _number(row, "bbox_max_longitude"))
    height = haversine_km(_number(row, "bbox_min_latitude"), 0, _number(row, "bbox_max_latitude"), 0)
    return max(0.0, width * height)
