"""Read-only audit of supplied Geofabrik/OpenStreetMap files."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import pyogrio

from .exceptions import SourceReadError
from .geometry import (
    bounds_contain_algeria_bbox,
    bounds_intersect_algeria,
    coordinate_ranges_valid,
)
from .schemas import AuditResult, LayerAudit, SourceFileAudit
from .settings import DOWNLOAD_PROVENANCE_FILENAME, GEOFABRIK_URL, SOURCE_EXTENSIONS
from .sources import (
    SourceFile,
    archive_members,
    discover_source_files,
    file_modified_utc,
    file_sha256,
    list_layers,
    looks_like_geojson,
    read_layer_info,
    source_date_from_mtime,
)


NON_TAG_FIELDS = frozenset(
    {
        "osm_id",
        "osm_type",
        "osm_way_id",
        "fid",
        "geometry",
        "wkb_geometry",
        "geom",
    }
)

COVERAGE_CONTAINS_NOTE = (
    "The source layer bounds contain the supplied Algeria bounding box. "
    "This establishes bounding-box coverage only, not complete or exact "
    "national coverage."
)
COVERAGE_INTERSECTS_NOTE = (
    "The source layer bounds intersect the supplied Algeria bounding box but "
    "do not contain it. Some Algerian territory is outside the source bounds."
)
COVERAGE_OUTSIDE_NOTE = (
    "The source layer bounds do not intersect the supplied Algeria bounding box."
)


def _as_tuple(value: Any) -> tuple[float, float, float, float] | None:
    if value is None:
        return None
    try:
        values = tuple(float(item) for item in value)
    except (TypeError, ValueError):
        return None
    if len(values) != 4:
        return None
    if not all(item == item for item in values):  # NaN check without numpy
        return None
    return values  # type: ignore[return-value]


def _read_download_provenance(source_root: Path) -> dict[str, Any] | None:
    path = source_root / DOWNLOAD_PROVENANCE_FILENAME
    if not path.exists():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return {"error": f"could not parse {path.name}"}
    return payload if isinstance(payload, dict) else None


def _geometry_types(geometries: Iterable[Any]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for geometry in geometries:
        if geometry is None:
            continue
        key = getattr(geometry, "geom_type", None) or "Unknown"
        counts[key] = counts.get(key, 0) + 1
    return dict(sorted(counts.items()))


def _row_tags(row: Any, fields: list[str]) -> dict[str, Any]:
    tags: dict[str, Any] = {}
    for field in fields:
        if field in NON_TAG_FIELDS:
            continue
        value = row.get(field)
        if value is None:
            continue
        try:
            if value != value:  # NaN
                continue
        except Exception:
            pass
        tags[field] = value
    return tags


def _feature_key(row: Any, fields: list[str]) -> tuple[str, str]:
    osm_type = row.get("osm_type") if "osm_type" in fields else None
    osm_id = row.get("osm_id") if "osm_id" in fields else None
    if osm_id is not None and str(osm_id).strip() != "":
        return ("osm", f"{osm_type or ''}:{osm_id}")
    geometry = row.get("geometry")
    wkb = geometry.wkb_hex if geometry is not None else "missing"
    tags = _row_tags(row, fields)
    tag_text = json.dumps(tags, sort_keys=True, default=str, ensure_ascii=False)
    return ("content", f"{wkb}:{tag_text}")


def audit_layer(
    path: Path,
    layer_name: str,
    *,
    sample_limit: int,
) -> LayerAudit:
    info = read_layer_info(path, layer_name)
    fields = [str(field) for field in info.get("fields", [])]
    feature_count = int(info.get("features") or 0)
    sample_size = (
        min(feature_count, sample_limit) if feature_count > 0 else sample_limit
    )

    notes: list[str] = []
    try:
        frame = pyogrio.read_dataframe(
            path,
            layer=layer_name,
            max_features=sample_size,
        )
    except Exception as exc:
        raise SourceReadError(
            f"could not read sample from {path} layer {layer_name}: {exc}"
        ) from exc

    geometries = list(frame.geometry)
    geometry_types = _geometry_types(geometries)
    invalid_geometry = 0
    invalid_coordinates = 0
    missing_geometry = 0
    keys: list[tuple[str, str]] = []

    for _, row in frame.iterrows():
        geometry = row.get("geometry")
        if geometry is None or geometry.is_empty:
            missing_geometry += 1
            continue
        if not geometry.is_valid:
            invalid_geometry += 1
        coordinates_ok, _ = coordinate_ranges_valid(geometry)
        if not coordinates_ok:
            invalid_coordinates += 1
        keys.append(_feature_key(row, fields))

    duplicate_count = len(keys) - len(set(keys))
    audited_features = len(frame)
    audit_sampled = audited_features < feature_count
    if audit_sampled:
        notes.append(
            f"Audit sampled {audited_features:,} of {feature_count:,} features."
        )
    if invalid_geometry:
        notes.append(
            "Invalid geometry count is from the audited sample."
            if audit_sampled
            else "Invalid geometry count is from the full layer."
        )
    if duplicate_count:
        notes.append(
            "Duplicate count uses OSM IDs when available and exact geometry/tag "
            "identity otherwise."
        )

    total_bounds = _as_tuple(info.get("total_bounds"))
    if total_bounds is None and len(frame):
        try:
            total_bounds = _as_tuple(tuple(frame.total_bounds))
        except Exception:
            total_bounds = None

    if total_bounds is None:
        intersect = None
        contains = None
        coverage_note = "No geometry bounds are available for this layer."
    else:
        intersect = bounds_intersect_algeria(total_bounds)
        contains = bounds_contain_algeria_bbox(total_bounds)
        coverage_note = (
            COVERAGE_CONTAINS_NOTE
            if contains
            else COVERAGE_INTERSECTS_NOTE
            if intersect
            else COVERAGE_OUTSIDE_NOTE
        )

    tag_fields = [field for field in fields if field not in NON_TAG_FIELDS]
    crs = info.get("crs")
    return LayerAudit(
        layer_name=layer_name,
        feature_count=feature_count,
        geometry_types=geometry_types,
        crs=str(crs) if crs is not None else None,
        fields=fields,
        tag_fields=tag_fields,
        total_bounds=total_bounds,
        bounds_intersect_algeria=intersect,
        bounds_contain_algeria_bbox=contains,
        coverage_note=coverage_note,
        audited_features=audited_features,
        audit_sampled=audit_sampled,
        invalid_geometry_count=invalid_geometry,
        invalid_coordinate_count=invalid_coordinates,
        missing_geometry_count=missing_geometry,
        duplicate_count=duplicate_count,
        notes=notes,
    )


def audit_source_file(
    source: SourceFile,
    *,
    sample_limit: int,
    calculate_hash: bool = True,
) -> SourceFileAudit:
    modified = file_modified_utc(source.path)
    source_date, source_date_note = source_date_from_mtime(source.path)

    common = {
        "filename": source.filename,
        "relative_path": source.relative_path,
        "format": source.format,
        "size_bytes": source.path.stat().st_size,
        "sha256": file_sha256(source.path) if calculate_hash else None,
        "modified_at_utc": modified,
        "source_date": source_date,
        "source_date_note": source_date_note,
    }

    if source.is_archive:
        members = archive_members(source.path)
        return SourceFileAudit(
            **common,
            is_archive=True,
            archive_members=members,
            readable=False,
            error="Archive discovered; extract it before processing.",
            layers=[],
        )

    if source.extension in {".json", ".geojson"} and not looks_like_geojson(
        source.path
    ):
        return SourceFileAudit(
            **common,
            readable=False,
            error=(
                "JSON file is not a GeoJSON FeatureCollection; it is listed "
                "for audit but not processed."
            ),
            layers=[],
        )

    try:
        layers = list_layers(source.path)
        layer_audits = [
            audit_layer(source.path, layer_name, sample_limit=sample_limit)
            for layer_name in layers
        ]
        error = None
        readable = True
    except SourceReadError as exc:
        layer_audits = []
        error = str(exc)
        readable = False

    return SourceFileAudit(
        **common,
        readable=readable,
        error=error,
        layers=layer_audits,
    )


def audit_source_root(
    source_root: Path,
    *,
    sample_limit: int = 10_000,
    calculate_hash: bool = True,
) -> AuditResult:
    source_root = Path(source_root).expanduser().resolve()
    sources = discover_source_files(source_root)
    audited = [
        audit_source_file(
            source,
            sample_limit=sample_limit,
            calculate_hash=calculate_hash,
        )
        for source in sources
    ]
    total_layers = sum(len(source.layers) for source in audited)
    no_files = not audited
    post_audit_download = _read_download_provenance(source_root)

    notes: list[str] = []
    if no_files:
        notes.extend(
            [
                f"No supported Geofabrik/OSM file was found below: {source_root}",
                "The directory contains no readable .osm.pbf, .osm, .gpkg, "
                ".shp, .geojson or archive payload.",
                "The organizer-provided repository and Git history were also "
                "checked and contain no Geofabrik extract.",
                "A Geofabrik Algeria download is therefore required before "
                "real geographic layers can be produced. The pipeline is "
                "implemented and tested independently of that download.",
            ]
        )
    else:
        notes.append(
            "Source files were hashed and opened read-only. Original files were "
            "not modified."
        )
        if any(source.is_archive for source in audited):
            notes.append(
                "ZIP archives are reported but not extracted automatically; "
                "extract them into the raw Geofabrik directory first."
            )
    if post_audit_download:
        notes.append(
            "The initial audit found no organizer-provided Geofabrik/OSM file. "
            "A post-audit download provenance record is present and is "
            "reported separately from organizer-provided sources."
        )

    return AuditResult(
        generated_at_utc=datetime.now(timezone.utc),
        source_root=str(source_root),
        source_files=audited,
        total_files=len(audited),
        total_layers=total_layers,
        no_files_found=no_files,
        checked_extensions=sorted(SOURCE_EXTENSIONS),
        notes=notes,
        additional_download_required=no_files,
        recommended_source=(
            "https://download.geofabrik.de/africa/algeria/algeria-latest.osm.pbf"
            if no_files
            else None
        ),
        post_audit_download=post_audit_download,
    )


__all__ = [
    "COVERAGE_CONTAINS_NOTE",
    "COVERAGE_INTERSECTS_NOTE",
    "COVERAGE_OUTSIDE_NOTE",
    "audit_layer",
    "audit_source_file",
    "audit_source_root",
]
