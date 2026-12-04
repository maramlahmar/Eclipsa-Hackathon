"""End-to-end tests for extraction, normalization and storage."""

from __future__ import annotations

import json
from pathlib import Path

import geopandas as gpd
import pandas as pd
import pyogrio
from pyproj import Transformer
from shapely.geometry import Point

from intelligence.geofabrik.service import GeofabrikService
from intelligence.geofabrik.sources import file_sha256

from .conftest import feature, point, sample_features, write_geojson


def read_layer(config, layer: str) -> gpd.GeoDataFrame:
    return pyogrio.read_dataframe(config.gpkg_path, layer=layer)


def stats_by_layer(result) -> dict[str, object]:
    return {item.layer_name: item for item in result.layers}


def test_extracts_all_requested_categories(config, raw_root: Path):
    write_geojson(raw_root / "sample.geojson", sample_features())
    result = GeofabrikService(config).process()

    assert result.total_output_features == 27
    assert config.gpkg_path.exists()
    stats = stats_by_layer(result)
    expected = {
        "settlements": 5,
        "healthcare": 3,
        "emergency_services": 2,
        "forests_vegetation": 4,
        "roads": 2,
        "air_transport": 2,
        "water_bodies": 2,
        "waterways": 1,
        "protected_areas": 2,
        "buildings": 3,
        "landuse_context": 1,
    }
    for layer, count in expected.items():
        assert stats[layer].output_features == count
        assert stats[layer].available is True
        frame = read_layer(config, layer)
        assert len(frame) == count
        assert frame.crs is not None and frame.crs.to_epsg() == 4326


def test_preserves_point_line_polygon_and_multipolygon(config, raw_root: Path):
    write_geojson(raw_root / "sample.geojson", sample_features())
    GeofabrikService(config).process()

    settlements = read_layer(config, "settlements")
    roads = read_layer(config, "roads")
    forests = read_layer(config, "forests_vegetation")

    assert set(settlements.geom_type) == {"Point"}
    assert set(roads.geom_type) == {"LineString"}
    assert set(forests.geom_type) == {"Polygon", "MultiPolygon"}
    assert len(forests[forests.geom_type == "MultiPolygon"]) == 1


def test_invalid_geometry_is_repaired_and_invalid_coordinate_excluded(
    config, raw_root: Path
):
    write_geojson(raw_root / "sample.geojson", sample_features())
    result = GeofabrikService(config).process()
    stats = stats_by_layer(result)

    assert stats["buildings"].repaired_geometries == 1
    assert stats["buildings"].output_features == 3
    assert stats["settlements"].invalid_or_excluded == 1
    assert stats["settlements"].output_features == 5

    buildings = read_layer(config, "buildings")
    assert bool(buildings.geometry.is_valid.all())
    assert buildings.geometry.notna().all()


def test_duplicate_ids_and_exact_content_are_removed(config, raw_root: Path):
    city = feature(
        osm_id=1,
        properties={"place": "city", "name": "Duplicate City"},
        geometry=point(3.0, 36.7),
    )
    same_id = feature(
        osm_id=1,
        properties={"place": "city", "name": "Duplicate City"},
        geometry=point(3.0, 36.7),
    )
    same_content_different_id = feature(
        osm_id=2,
        properties={"place": "city", "name": "Duplicate City"},
        geometry=point(3.0, 36.7),
    )
    write_geojson(
        raw_root / "duplicates.geojson",
        [city, same_id, same_content_different_id],
    )
    result = GeofabrikService(config).process(categories=["settlements"])
    stats = stats_by_layer(result)["settlements"]

    assert stats.input_features == 3
    assert stats.output_features == 1
    assert stats.duplicates_removed == 2
    assert len(read_layer(config, "settlements")) == 1


def test_missing_attributes_are_preserved_as_null(config, raw_root: Path):
    write_geojson(raw_root / "sample.geojson", sample_features())
    GeofabrikService(config).process()
    settlements = read_layer(config, "settlements")
    village = settlements[settlements["osm_id"] == "102"].iloc[0]

    assert pd.isna(village["name"])
    assert village["place"] == "village"
    assert json.loads(village["osm_tags"])["place"] == "village"


def test_algeria_filter_excludes_outside_feature(config, raw_root: Path):
    write_geojson(raw_root / "sample.geojson", sample_features())
    result = GeofabrikService(config).process(algeria_only=True)
    stats = stats_by_layer(result)["settlements"]
    assert stats.output_features == 4
    assert stats.spatial_filtered_out == 1

    settlements = read_layer(config, "settlements")
    assert "Outside Algeria" not in set(settlements["name"])


def test_original_source_file_is_unchanged(config, raw_root: Path):
    source_path = write_geojson(raw_root / "sample.geojson", sample_features())
    before_hash = file_sha256(source_path)
    before_stat = source_path.stat()

    GeofabrikService(config).process()

    assert file_sha256(source_path) == before_hash
    after_stat = source_path.stat()
    assert after_stat.st_size == before_stat.st_size
    assert after_stat.st_mtime_ns == before_stat.st_mtime_ns


def test_save_and_reload_processed_geopackage(config, raw_root: Path):
    write_geojson(raw_root / "sample.geojson", sample_features())
    service = GeofabrikService(config)
    service.process()

    assert config.gpkg_path.exists()
    validation = service.validate()
    assert validation.exists is True
    assert validation.total_features == 27
    assert any(layer["layer"] == "roads" for layer in validation.layers)
    assert all(layer["crs"] and "4326" in str(layer["crs"]) for layer in validation.layers)


def test_coordinate_transformation_from_projected_crs(config, raw_root: Path):
    transformer = Transformer.from_crs("EPSG:4326", "EPSG:32631", always_xy=True)
    easting, northing = transformer.transform(3.0, 36.7)
    frame = gpd.GeoDataFrame(
        {
            "osm_id": [1],
            "osm_type": ["node"],
            "place": ["city"],
            "name": ["Projected City"],
        },
        geometry=[Point(easting, northing)],
        crs="EPSG:32631",
    )
    source_path = raw_root / "projected.gpkg"
    pyogrio.write_dataframe(frame, source_path, layer="places", driver="GPKG")

    result = GeofabrikService(config).process(categories=["settlements"])
    assert result.total_output_features == 1
    settlements = read_layer(config, "settlements")
    assert "32631" in str(settlements["source_crs"].iloc[0])
    assert abs(settlements.geometry.iloc[0].x - 3.0) < 0.0001
    assert abs(settlements.geometry.iloc[0].y - 36.7) < 0.0001


def test_empty_source_produces_explicit_zero_result_and_report(config):
    service = GeofabrikService(config)
    result = service.process()

    assert result.total_input_features == 0
    assert result.total_output_features == 0
    assert len(result.unavailable_categories) == 11
    assert not config.gpkg_path.exists()
    assert (config.data_root / "docs" / "DATA_SOURCES" / "GEOFABRIK_AUDIT.md").exists()
    assert (config.data_root / result.manifest_path).exists()
    assert any("No readable Geofabrik/OSM source" in note for note in result.notes)


def test_module_layer_index_and_manifest_are_written(config, raw_root: Path):
    write_geojson(raw_root / "sample.geojson", sample_features())
    result = GeofabrikService(config).process()

    module_path = config.data_root / "03_MODULE_DATA" / "P02_FIREFUTURE" / "GEOFABRIK_LAYERS.json"
    assert module_path.exists()
    payload = json.loads(module_path.read_text(encoding="utf-8"))
    assert payload["module"] == "P02_FIREFUTURE"
    assert "healthcare" in payload["layers"]
    assert payload["output_gpkg"].endswith("vigifeu_geofabrik.gpkg")

    manifest_path = config.data_root / result.manifest_path
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["data_source"] == "Geofabrik / OpenStreetMap"
    assert manifest["license"] == "Open Database License (ODbL) 1.0"
    assert "© OpenStreetMap contributors" in manifest["attribution"]
    assert manifest["output_sha256"]


def test_selected_category_only_writes_requested_layer(config, raw_root: Path):
    write_geojson(raw_root / "sample.geojson", sample_features())
    result = GeofabrikService(config).process(categories=["roads"])

    assert [layer.layer_name for layer in result.layers] == ["roads"]
    assert len(result.unavailable_categories) == 0
    assert read_layer(config, "roads").shape[0] == 2
    assert "settlements" not in [name for name, _ in pyogrio.list_layers(config.gpkg_path)]
