"""Contract tests for the Increment 3 map data sources.

These tests read the real persisted P01/P2 artifacts through the API. They do
not invent geometry or incidents; they assert that what the map consumes is
exactly what the P01/P2 pipelines produced.
"""

import json
import math
from pathlib import Path

import pandas as pd
from fastapi.testclient import TestClient

from backend.main import app

client = TestClient(app)
ROOT = Path(__file__).resolve().parents[2]
RUNS = ROOT / "data" / "03_MODULE_DATA" / "P01_FIREFINGERPRINT" / "runs"


def _get_incidents():
    response = client.get("/api/p1/incidents", params={"limit": 200})
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    return payload["items"]


def test_every_incident_has_zone_geometry_and_counts():
    items = _get_incidents()
    assert items, "P01 run must be persisted before map contract tests"

    for incident in items:
        assert incident["incident_id"]
        assert isinstance(incident["latitude"], (int, float))
        assert isinstance(incident["longitude"], (int, float))
        assert -90 <= incident["latitude"] <= 90
        assert -180 <= incident["longitude"] <= 180

        bbox = incident.get("bbox")
        assert bbox, f"{incident['incident_id']} is missing a real bbox"
        assert bbox["min_latitude"] <= bbox["max_latitude"]
        assert bbox["min_longitude"] <= bbox["max_longitude"]

        area = incident.get("estimated_area_km2")
        assert area is not None and area >= 0
        assert incident.get("geometry_note")

        # Zone observation count must match the persisted DBSCAN membership.
        assert int(incident["observation_count"]) > 0
        assert int(incident["observations_available"]) == int(incident["observation_count"])


def test_zone_click_returns_the_same_real_observations():
    items = _get_incidents()
    for incident in items:
        incident_id = incident["incident_id"]
        response = client.get(f"/api/p1/incidents/{incident_id}/observations")
        assert response.status_code == 200
        payload = response.json()
        assert payload["status"] == "ok"
        assert payload["incident_id"] == incident_id
        assert payload["count"] == int(incident["observation_count"])
        assert len(payload["items"]) == payload["count"]
        assert payload["first_observation_utc"] == incident["start_time_utc"]
        assert payload["last_observation_utc"] == incident["end_time_utc"]

        for observation in payload["items"]:
            assert observation["detection_id"]
            assert observation["cluster_id"]
            assert observation["satellite"]
            assert observation["acq_datetime_utc"]
            assert observation["source_file"] == "firms_thermal_detections_15000.csv"


def test_unknown_incident_is_reported_not_invented():
    response = client.get("/api/p1/incidents/P01-DOES-NOT-EXIST/observations")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "not_found"
    assert payload["count"] == 0
    assert payload["items"] == []


def _haversine_km(lat1, lon1, lat2, lon2):
    radius = 6371.0088
    p = math.pi / 180.0
    x = math.sin((lat2 - lat1) * p / 2) ** 2 + math.cos(lat1 * p) * math.cos(lat2 * p) * math.sin((lon2 - lon1) * p / 2) ** 2
    return 2 * radius * math.asin(math.sqrt(x))


def _bbox_area_km2(bbox):
    lat0 = (bbox["min_latitude"] + bbox["max_latitude"]) / 2
    width = _haversine_km(lat0, bbox["min_longitude"], lat0, bbox["max_longitude"])
    height = _haversine_km(bbox["min_latitude"], 0.0, bbox["max_latitude"], 0.0)
    return max(0.0, width * height)


def test_bbox_is_union_of_actual_dbscan_members():
    """Each incident bbox must be the real extent of its DBSCAN cluster members."""
    incidents = {item["incident_id"]: item for item in _get_incidents()}
    membership = json.loads((RUNS / "latest_incident_observations.json").read_text(encoding="utf-8"))["items"]
    assignments = pd.read_csv(RUNS / "latest_assignments.csv", keep_default_na=False, dtype=str)
    keep = (
        (assignments["cluster_id"].str.len() > 0)
        & (assignments["is_noise"].str.lower() != "true")
        & (assignments["is_excluded"].str.lower() != "true")
    )
    assignments = assignments[keep].copy()
    assignments["lat"] = assignments["latitude"].astype(float)
    assignments["lon"] = assignments["longitude"].astype(float)

    total_members = 0
    for incident_id, incident in incidents.items():
        rows = membership[incident_id]["items"]
        cluster_ids = {row["cluster_id"] for row in rows}
        assert len(cluster_ids) >= 1
        members = assignments[assignments["cluster_id"].isin(cluster_ids)]
        assert len(members) == len(rows), incident_id
        total_members += len(members)

        expected = {
            "min_latitude": members["lat"].min(),
            "min_longitude": members["lon"].min(),
            "max_latitude": members["lat"].max(),
            "max_longitude": members["lon"].max(),
        }
        actual = incident["bbox"]
        for key, value in expected.items():
            assert abs(actual[key] - value) <= 1e-6, (incident_id, key, actual[key], value)

        expected_area = _bbox_area_km2(expected)
        assert abs(incident["estimated_area_km2"] - expected_area) <= 1e-3, incident_id
        assert "not a verified fire perimeter" in incident["geometry_note"]

    # Every non-noise cluster member is accounted for by exactly one incident.
    assert total_members == len(assignments)


def test_latest_p2_forecasts_use_real_geojson_geometry():
    response = client.get("/api/p2/forecasts/latest")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["count"] > 0

    for item in payload["items"]:
        assert item["incident_id"]
        assert item["forecasts"], "P2 forecast must include horizon geometries"
        for forecast in item["forecasts"]:
            assert forecast["geometry"]["type"] in {"Polygon", "MultiPolygon"}
            assert float(forecast["horizon_hours"]) > 0
            assert forecast.get("scenario_area_km2") is not None
