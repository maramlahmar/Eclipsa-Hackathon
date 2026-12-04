from __future__ import annotations

from intelligence.fire.temporal import TemporalConfig, associate_clusters, haversine_km


def cluster(cid, window, start, lat=35.0, lon=2.0, radius=1.0, investigations=0):
    return {
        "cluster_id": cid,
        "window_id": window,
        "window_start_utc": start,
        "window_end_utc": start.replace("00:00:00", "06:00:00"),
        "first_observation_utc": start,
        "last_observation_utc": start,
        "observation_count": 3,
        "centroid_latitude": lat,
        "centroid_longitude": lon,
        "bbox_min_latitude": lat - 0.01,
        "bbox_max_latitude": lat + 0.01,
        "bbox_min_longitude": lon - 0.01,
        "bbox_max_longitude": lon + 0.01,
        "max_distance_from_centroid_km": radius,
        "investigation_required_count": investigations,
    }


def test_haversine_distinguishes_geographic_distance_and_wraps_longitude():
    assert 110 < haversine_km(0, 0, 0, 1) < 112
    assert haversine_km(0, 179.9, 0, -179.9) < 23


def test_association_uses_explicit_temporal_spatial_link_not_dbscan_id():
    a = cluster("same-dbscan-id", "w1", "2024-01-01T00:00:00Z")
    b = cluster("same-dbscan-id", "w2", "2024-01-01T06:00:00Z", lat=35.01)
    c = cluster("near-but-too-late", "w3", "2024-01-10T00:00:00Z", lat=35.02)
    nodes, edges, events = associate_clusters([a, b, c])
    assert len(edges) == 1
    assert edges[0]["association_type"] == "confirmed_observation_continuity"
    assert nodes[0]["event_id"] == nodes[1]["event_id"]
    assert nodes[2]["event_id"] != nodes[0]["event_id"]
    assert len(events) == 2


def test_uncertain_association_for_longer_gap_or_investigation_flag():
    a = cluster("a", "w1", "2024-01-01T00:00:00Z", investigations=1)
    b = cluster("b", "w2", "2024-01-02T00:00:00Z", investigations=0)
    _, edges, _ = associate_clusters([a, b])
    assert len(edges) == 1
    assert edges[0]["association_type"] == "uncertain_association"


def test_split_and_merge_detected_from_branching_associations():
    source = cluster("s", "w1", "2024-01-01T00:00:00Z")
    left = cluster("l", "w2", "2024-01-01T06:00:00Z", lat=34.99)
    right = cluster("r", "w2", "2024-01-01T06:00:00Z", lat=35.01)
    nodes, edges, events = associate_clusters([source, left, right])
    assert len(edges) == 2
    assert next(n for n in nodes if n["cluster_id"] == "s")["split_outdegree"] == 2
    assert len(events) == 1
    # A later cluster compatible with both prior branches is a merge.
    target = cluster("t", "w3", "2024-01-01T12:00:00Z")
    nodes, edges, _ = associate_clusters([left, right, target])
    assert len(edges) == 2
    assert next(n for n in nodes if n["cluster_id"] == "t")["merge_indegree"] == 2


def test_configurable_threshold_and_same_window_separation():
    a = cluster("a", "w1", "2024-01-01T00:00:00Z")
    same_window = cluster("b", "w1", "2024-01-01T01:00:00Z")
    far = cluster("c", "w2", "2024-01-01T06:00:00Z", lat=36.0)
    _, edges, _ = associate_clusters([a, same_window, far], TemporalConfig(max_centroid_distance_km=1))
    assert edges == []


def test_temporal_config_rejects_negative_thresholds():
    try:
        TemporalConfig(max_association_gap_hours=-1)
    except ValueError as exc:
        assert "non-negative" in str(exc)
    else:
        raise AssertionError("expected negative threshold to be rejected")
