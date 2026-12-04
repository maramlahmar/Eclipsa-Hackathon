"""Deterministic synthetic fixtures for Geofabrik pipeline tests.

These fixtures are test-only. They are not presented as real geography and are
never written into the project's raw-data directories.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from intelligence.geofabrik.settings import GeofabrikConfig


def polygon(coordinates: list[list[float]]) -> dict[str, Any]:
    return {"type": "Polygon", "coordinates": [coordinates]}


def point(longitude: float, latitude: float) -> dict[str, Any]:
    return {"type": "Point", "coordinates": [longitude, latitude]}


def feature(
    *,
    osm_id: int | str,
    osm_type: str = "node",
    properties: dict[str, Any] | None = None,
    geometry: dict[str, Any] | None = None,
) -> dict[str, Any]:
    props = {"osm_id": osm_id, "osm_type": osm_type}
    props.update(properties or {})
    return {
        "type": "Feature",
        "properties": props,
        "geometry": geometry,
    }


def sample_features() -> list[dict[str, Any]]:
    return [
        feature(
            osm_id=100,
            properties={"place": "city", "name": "Test City"},
            geometry=point(3.0, 36.7),
        ),
        feature(
            osm_id=101,
            properties={"place": "town", "name": "Test Town"},
            geometry=point(2.5, 36.5),
        ),
        feature(
            osm_id=102,
            properties={"place": "village"},
            geometry=point(1.5, 35.5),
        ),
        feature(
            osm_id=103,
            properties={"place": "hamlet"},
            geometry=point(0.5, 34.5),
        ),
        feature(
            osm_id=104,
            properties={"place": "isolated_dwelling"},
            geometry=point(0.4, 34.4),
        ),
        feature(
            osm_id=200,
            properties={"amenity": "hospital", "name": "Test Hospital"},
            geometry=point(3.1, 36.8),
        ),
        feature(
            osm_id=201,
            osm_type="way",
            properties={"amenity": "clinic", "building": "yes"},
            geometry=polygon(
                [
                    [2.85, 36.55],
                    [2.95, 36.55],
                    [2.95, 36.65],
                    [2.85, 36.65],
                    [2.85, 36.55],
                ]
            ),
        ),
        feature(
            osm_id=202,
            properties={"amenity": "doctors"},
            geometry=point(2.8, 36.4),
        ),
        feature(
            osm_id=300,
            properties={"amenity": "fire_station"},
            geometry=point(3.2, 36.9),
        ),
        feature(
            osm_id=301,
            properties={"emergency": "fire_hydrant"},
            geometry=point(3.21, 36.91),
        ),
        feature(
            osm_id=400,
            osm_type="way",
            properties={"landuse": "forest", "name": "Test Forest"},
            geometry=polygon(
                [
                    [2.0, 36.0],
                    [2.2, 36.0],
                    [2.2, 36.2],
                    [2.0, 36.2],
                    [2.0, 36.0],
                ]
            ),
        ),
        feature(
            osm_id=401,
            osm_type="way",
            properties={"natural": "wood"},
            geometry=polygon(
                [
                    [2.3, 36.1],
                    [2.4, 36.1],
                    [2.4, 36.2],
                    [2.3, 36.2],
                    [2.3, 36.1],
                ]
            ),
        ),
        feature(
            osm_id=402,
            osm_type="way",
            properties={"natural": "scrub"},
            geometry=polygon(
                [
                    [2.5, 36.1],
                    [2.6, 36.1],
                    [2.6, 36.2],
                    [2.5, 36.2],
                    [2.5, 36.1],
                ]
            ),
        ),
        feature(
            osm_id=403,
            osm_type="relation",
            properties={"natural": "wood"},
            geometry={
                "type": "MultiPolygon",
                "coordinates": [
                    [
                        [
                            [2.7, 36.1],
                            [2.8, 36.1],
                            [2.8, 36.2],
                            [2.7, 36.2],
                            [2.7, 36.1],
                        ]
                    ],
                    [
                        [
                            [2.9, 36.1],
                            [3.0, 36.1],
                            [3.0, 36.2],
                            [2.9, 36.2],
                            [2.9, 36.1],
                        ]
                    ],
                ],
            },
        ),
        feature(
            osm_id=500,
            osm_type="way",
            properties={"highway": "primary", "name": "Test Road"},
            geometry={
                "type": "LineString",
                "coordinates": [[2.0, 36.0], [2.5, 36.5], [3.0, 36.7]],
            },
        ),
        feature(
            osm_id=501,
            osm_type="way",
            properties={"highway": "track"},
            geometry={
                "type": "LineString",
                "coordinates": [[2.1, 36.1], [2.2, 36.2]],
            },
        ),
        feature(
            osm_id=600,
            properties={"aeroway": "aerodrome", "name": "Test Aerodrome"},
            geometry=point(3.4, 36.8),
        ),
        feature(
            osm_id=601,
            osm_type="way",
            properties={"aeroway": "runway"},
            geometry={
                "type": "LineString",
                "coordinates": [[3.35, 36.75], [3.45, 36.85]],
            },
        ),
        feature(
            osm_id=700,
            osm_type="way",
            properties={"natural": "water"},
            geometry=polygon(
                [
                    [1.8, 35.8],
                    [1.9, 35.8],
                    [1.9, 35.9],
                    [1.8, 35.9],
                    [1.8, 35.8],
                ]
            ),
        ),
        feature(
            osm_id=701,
            osm_type="way",
            properties={"landuse": "reservoir"},
            geometry=polygon(
                [
                    [1.95, 35.8],
                    [2.05, 35.8],
                    [2.05, 35.9],
                    [1.95, 35.9],
                    [1.95, 35.8],
                ]
            ),
        ),
        feature(
            osm_id=702,
            osm_type="way",
            properties={"waterway": "river"},
            geometry={
                "type": "LineString",
                "coordinates": [[1.8, 35.7], [2.0, 35.8], [2.2, 35.9]],
            },
        ),
        feature(
            osm_id=800,
            osm_type="relation",
            properties={"boundary": "protected_area", "protect_class": "2"},
            geometry=polygon(
                [
                    [2.2, 36.3],
                    [2.4, 36.3],
                    [2.4, 36.5],
                    [2.2, 36.5],
                    [2.2, 36.3],
                ]
            ),
        ),
        feature(
            osm_id=801,
            osm_type="way",
            properties={"leisure": "nature_reserve"},
            geometry=polygon(
                [
                    [2.45, 36.3],
                    [2.55, 36.3],
                    [2.55, 36.4],
                    [2.45, 36.4],
                    [2.45, 36.3],
                ]
            ),
        ),
        feature(
            osm_id=900,
            osm_type="way",
            properties={"building": "yes"},
            geometry=polygon(
                [
                    [3.3, 36.6],
                    [3.31, 36.6],
                    [3.31, 36.61],
                    [3.3, 36.61],
                    [3.3, 36.6],
                ]
            ),
        ),
        feature(
            osm_id=1000,
            osm_type="way",
            properties={"landuse": "residential"},
            geometry=polygon(
                [
                    [3.5, 36.5],
                    [3.6, 36.5],
                    [3.6, 36.6],
                    [3.5, 36.6],
                    [3.5, 36.5],
                ]
            ),
        ),
        feature(
            osm_id=1100,
            properties={"place": "city", "name": "Outside Algeria"},
            geometry=point(100.0, 0.0),
        ),
        feature(
            osm_id=1200,
            osm_type="way",
            properties={"building": "yes"},
            geometry=polygon(
                [
                    [3.6, 36.6],
                    [3.7, 36.7],
                    [3.6, 36.7],
                    [3.7, 36.6],
                    [3.6, 36.6],
                ]
            ),
        ),
        feature(
            osm_id=1300,
            properties={"place": "village"},
            geometry=point(200.0, 100.0),
        ),
    ]


def write_geojson(path: Path, features: list[dict[str, Any]]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "type": "FeatureCollection",
        "name": "synthetic_geofabrik_test",
        "features": features,
    }
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def write_osm_xml(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    xml = """<?xml version="1.0" encoding="UTF-8"?>
<osm version="0.6" generator="synthetic-test">
  <node id="1" lat="36.7" lon="3.0"><tag k="place" v="city"/><tag k="name" v="OSM City"/></node>
  <node id="2" lat="36.8" lon="3.1"><tag k="amenity" v="hospital"/></node>
  <node id="3" lat="36.9" lon="3.2"><tag k="amenity" v="fire_station"/></node>
  <node id="4" lat="36.0" lon="2.0"/>
  <node id="5" lat="36.0" lon="2.2"/>
  <node id="6" lat="36.2" lon="2.2"/>
  <node id="7" lat="36.2" lon="2.0"/>
  <node id="8" lat="36.6" lon="3.3"/>
  <node id="9" lat="36.6" lon="3.31"/>
  <node id="10" lat="36.61" lon="3.31"/>
  <node id="11" lat="36.61" lon="3.3"/>
  <node id="12" lat="36.0" lon="2.0"/>
  <node id="13" lat="36.5" lon="2.5"/>
  <node id="14" lat="35.7" lon="1.8"/>
  <node id="15" lat="35.8" lon="2.0"/>
  <node id="30" lat="36.1" lon="2.7"/>
  <node id="31" lat="36.1" lon="2.8"/>
  <node id="32" lat="36.2" lon="2.8"/>
  <node id="33" lat="36.2" lon="2.7"/>
  <way id="100">
    <nd ref="4"/><nd ref="5"/><nd ref="6"/><nd ref="7"/><nd ref="4"/>
    <tag k="landuse" v="forest"/><tag k="name" v="OSM Forest"/>
  </way>
  <way id="101">
    <nd ref="8"/><nd ref="9"/><nd ref="10"/><nd ref="11"/><nd ref="8"/>
    <tag k="building" v="yes"/>
  </way>
  <way id="102">
    <nd ref="12"/><nd ref="13"/>
    <tag k="highway" v="secondary"/>
  </way>
  <way id="103">
    <nd ref="14"/><nd ref="15"/>
    <tag k="waterway" v="river"/>
  </way>
  <way id="104">
    <nd ref="30"/><nd ref="31"/><nd ref="32"/><nd ref="33"/><nd ref="30"/>
  </way>
  <relation id="200">
    <member type="way" ref="104" role="outer"/>
    <tag k="type" v="multipolygon"/>
    <tag k="natural" v="wood"/>
    <tag k="name" v="OSM Relation Wood"/>
  </relation>
</osm>
"""
    path.write_text(xml, encoding="utf-8")
    return path


@pytest.fixture
def raw_root(tmp_path: Path) -> Path:
    root = tmp_path / "raw"
    root.mkdir()
    return root


@pytest.fixture
def config(tmp_path: Path, raw_root: Path) -> GeofabrikConfig:
    return GeofabrikConfig(
        data_root=tmp_path,
        source_root=raw_root,
        processed_root=tmp_path / "processed",
        documentation_root=tmp_path / "docs",
        chunk_size=3,
        audit_sample_limit=500,
    )
