"""Tests for read-only Geofabrik/OSM source audit."""

from __future__ import annotations

import json
from pathlib import Path

from intelligence.geofabrik.audit import audit_source_root
from intelligence.geofabrik.service import GeofabrikService
from intelligence.geofabrik.sources import discover_source_files

from .conftest import sample_features, write_geojson


def test_audit_geojson_reports_structure_counts_and_quality(config, raw_root: Path):
    write_geojson(raw_root / "sample.geojson", sample_features())
    service = GeofabrikService(config)
    audit = service.audit(write_report=True)

    assert audit.no_files_found is False
    assert audit.total_files == 1
    assert audit.total_layers >= 1
    assert audit.additional_download_required is False
    assert audit.report_path.endswith("GEOFABRIK_AUDIT.md")

    source = audit.source_files[0]
    assert source.filename == "sample.geojson"
    assert source.format == "GeoJSON"
    assert source.readable is True
    assert len(source.sha256 or "") == 64
    assert source.layers

    layer = source.layers[0]
    assert layer.feature_count == len(sample_features())
    assert layer.crs is not None and "4326" in layer.crs
    assert layer.total_bounds is not None
    assert layer.bounds_intersect_algeria is True
    assert layer.bounds_contain_algeria_bbox is False
    assert layer.invalid_geometry_count >= 1
    assert layer.invalid_coordinate_count >= 1
    assert "place" in layer.tag_fields
    assert "geometry" not in layer.tag_fields

    report = (config.data_root / "docs" / "DATA_SOURCES" / "GEOFABRIK_AUDIT.md")
    assert report.exists()
    text = report.read_text(encoding="utf-8")
    assert "Geofabrik / OpenStreetMap Audit" in text
    assert "sample.geojson" in text
    assert "No organizer-provided" not in text


def test_audit_with_no_files_is_explicit(config):
    service = GeofabrikService(config)
    audit = service.audit(write_report=True)

    assert audit.no_files_found is True
    assert audit.total_files == 0
    assert audit.total_layers == 0
    assert audit.additional_download_required is True
    assert audit.recommended_source and "algeria" in audit.recommended_source
    assert any("No supported Geofabrik/OSM file" in note for note in audit.notes)

    report = config.data_root / "docs" / "DATA_SOURCES" / "GEOFABRIK_AUDIT.md"
    text = report.read_text(encoding="utf-8")
    assert "No organizer-provided Geofabrik/OpenStreetMap dataset was found" in text
    assert "Additional downloads" in text


def test_audit_archive_is_reported_without_extraction(config, raw_root: Path):
    import zipfile

    archive_path = raw_root / "algeria-latest-free.gpkg.zip"
    with zipfile.ZipFile(archive_path, "w") as archive:
        archive.writestr("algeria.gpkg", b"not a real gpkg")

    audit = GeofabrikService(config).audit(write_report=True)
    source = audit.source_files[0]
    assert source.is_archive is True
    assert source.readable is False
    assert "algeria.gpkg" in source.archive_members
    assert audit.additional_download_required is False


def test_non_geojson_json_is_listed_but_not_processed(config, raw_root: Path):
    (raw_root / "not_geojson.json").write_text(
        json.dumps({"hello": "world"}), encoding="utf-8"
    )
    audit = GeofabrikService(config).audit(write_report=True)
    source = audit.source_files[0]
    assert source.readable is False
    assert "not a GeoJSON" in (source.error or "")


def test_discovery_ignores_gitkeep_and_unsupported_files(raw_root: Path):
    (raw_root / ".gitkeep").write_text("", encoding="utf-8")
    (raw_root / "notes.txt").write_text("ignore", encoding="utf-8")
    write_geojson(raw_root / "sample.geojson", sample_features())
    sources = discover_source_files(raw_root)
    assert [item.filename for item in sources] == ["sample.geojson"]
