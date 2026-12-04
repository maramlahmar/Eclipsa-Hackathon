"""Streaming readers for OSM PBF/XML and tabular GIS sources."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterator, Mapping

import pyogrio
from shapely.geometry import LineString, MultiPolygon, Point, Polygon
from shapely.geometry.base import BaseGeometry

from .exceptions import SourceReadError, UnsupportedSourceFormatError
from .settings import OSM_EXTENSIONS
from .sources import SourceFile, list_layers, read_layer_info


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


@dataclass(frozen=True, slots=True)
class RawFeature:
    """One source feature before validation, classification and normalization."""

    geometry: BaseGeometry | None
    tags: dict[str, Any]
    osm_type: str | None
    osm_id: str | None
    osm_way_id: str | None
    source_layer: str
    source_file: str
    original_crs: str | None = None


FeatureCallback = Callable[[RawFeature], None]


def _osmium_tags(tags: Any) -> dict[str, Any]:
    return {str(tag.k): str(tag.v) for tag in tags}


def _safe_float(value: Any) -> float | None:
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if result == result else None


def _build_area_geometry(area: Any) -> BaseGeometry | None:
    """Build a Polygon/MultiPolygon from pyosmium's assembled area rings."""

    outer_rings = list(area.outer_rings())
    if not outer_rings:
        return None

    polygons: list[Polygon] = []
    for outer in outer_rings:
        shell = [(_safe_float(node.lon), _safe_float(node.lat)) for node in outer]
        if len(shell) < 4 or any(
            lon is None or lat is None for lon, lat in shell
        ):
            continue
        if shell[0] != shell[-1]:
            shell.append(shell[0])
        holes: list[list[tuple[float, float]]] = []
        try:
            inner_rings = area.inner_rings(outer)
        except Exception:
            inner_rings = []
        for inner in inner_rings:
            ring = [(_safe_float(node.lon), _safe_float(node.lat)) for node in inner]
            if len(ring) < 4 or any(
                lon is None or lat is None for lon, lat in ring
            ):
                continue
            if ring[0] != ring[-1]:
                ring.append(ring[0])
            holes.append(ring)  # type: ignore[arg-type]
        try:
            polygons.append(Polygon(shell, holes))  # type: ignore[arg-type]
        except Exception:
            continue

    if not polygons:
        return None
    if len(polygons) == 1:
        return polygons[0]
    return MultiPolygon(polygons)


def _stream_osm(source: SourceFile, callback: FeatureCallback) -> None:
    try:
        import osmium
    except ImportError as exc:  # pragma: no cover - exercised only without dependency
        raise UnsupportedSourceFormatError(
            "pyosmium is required to read .osm.pbf/.osm sources"
        ) from exc

    source_path = str(source.path)

    class Handler(osmium.SimpleHandler):
        def node(self, node: Any) -> None:
            tags = _osmium_tags(node.tags)
            if not tags:
                return
            callback(
                RawFeature(
                    geometry=Point(float(node.lon), float(node.lat)),
                    tags=tags,
                    osm_type="node",
                    osm_id=str(node.id),
                    osm_way_id=None,
                    source_layer="osm_nodes",
                    source_file=source.relative_path,
                    original_crs="EPSG:4326",
                )
            )

        def way(self, way: Any) -> None:
            tags = _osmium_tags(way.tags)
            if not tags:
                return
            coordinates: list[tuple[float, float]] = []
            try:
                for node in way.nodes:
                    coordinates.append((float(node.lon), float(node.lat)))
            except Exception:
                coordinates = []
            geometry: BaseGeometry | None = (
                LineString(coordinates) if len(coordinates) >= 2 else None
            )
            if len(coordinates) == 1:
                geometry = Point(coordinates[0])
            callback(
                RawFeature(
                    geometry=geometry,
                    tags=tags,
                    osm_type="way",
                    osm_id=str(way.id),
                    osm_way_id=str(way.id),
                    source_layer="osm_ways",
                    source_file=source.relative_path,
                    original_crs="EPSG:4326",
                )
            )

        def area(self, area: Any) -> None:
            tags = _osmium_tags(area.tags)
            if not tags:
                return
            geometry = _build_area_geometry(area)
            osm_type = "way" if area.from_way() else "relation"
            callback(
                RawFeature(
                    geometry=geometry,
                    tags=tags,
                    osm_type=osm_type,
                    osm_id=str(area.orig_id()),
                    osm_way_id=(
                        str(area.orig_id()) if osm_type == "way" else None
                    ),
                    source_layer="osm_areas",
                    source_file=source.relative_path,
                    original_crs="EPSG:4326",
                )
            )

    try:
        handler = Handler()
        handler.apply_file(source_path, locations=True)
    except Exception as exc:
        raise SourceReadError(f"could not read OSM source {source.path}: {exc}") from exc


def _tags_from_row(row: Any, fields: list[str]) -> dict[str, Any]:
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


def _stream_tabular(
    source: SourceFile,
    callback: FeatureCallback,
    *,
    chunk_size: int,
    assume_crs: str | None,
) -> None:
    try:
        layers = list_layers(source.path)
    except Exception as exc:
        raise SourceReadError(f"could not list layers in {source.path}: {exc}") from exc

    if not layers:
        raise SourceReadError(f"no readable layers found in {source.path}")

    for layer_name in layers:
        info = read_layer_info(source.path, layer_name)
        fields = [str(field) for field in info.get("fields", [])]
        feature_count = int(info.get("features") or 0)
        if feature_count == 0:
            continue
        source_crs = str(info.get("crs")) if info.get("crs") is not None else None
        assume = source_crs is None
        if assume and assume_crs:
            source_crs = assume_crs
        offset = 0
        while True:
            try:
                frame = pyogrio.read_dataframe(
                    source.path,
                    layer=layer_name,
                    skip_features=offset,
                    max_features=chunk_size,
                )
            except Exception as exc:
                raise SourceReadError(
                    f"could not read {source.path} layer {layer_name}: {exc}"
                ) from exc
            if frame.empty:
                break
            if source_crs:
                try:
                    frame = frame.set_crs(source_crs, allow_override=True).to_crs(
                        "EPSG:4326"
                    )
                except Exception as exc:
                    raise SourceReadError(
                        f"could not transform {source.path} layer {layer_name} "
                        f"from {source_crs} to EPSG:4326: {exc}"
                    ) from exc
            for _, row in frame.iterrows():
                geometry = row.get("geometry")
                osm_id = row.get("osm_id") if "osm_id" in fields else None
                osm_type = row.get("osm_type") if "osm_type" in fields else None
                osm_way_id = (
                    row.get("osm_way_id") if "osm_way_id" in fields else None
                )
                callback(
                    RawFeature(
                        geometry=geometry
                        if isinstance(geometry, BaseGeometry)
                        else None,
                        tags=_tags_from_row(row, fields),
                        osm_type=str(osm_type) if osm_type is not None else None,
                        osm_id=str(osm_id) if osm_id is not None else None,
                        osm_way_id=(
                            str(osm_way_id) if osm_way_id is not None else None
                        ),
                        source_layer=layer_name,
                        source_file=source.relative_path,
                        original_crs=source_crs,
                    )
                )
            offset += len(frame)
            if len(frame) < chunk_size:
                break


def stream_source(
    source: SourceFile,
    callback: FeatureCallback,
    *,
    chunk_size: int,
    assume_crs: str | None = "EPSG:4326",
) -> None:
    """Stream all features from one source through ``callback``.

    OSM PBF/XML is read with pyosmium so geometry assembly does not require
    loading the entire extract at once. Tabular layers are read in bounded
    chunks with pyogrio.
    """

    if source.is_archive:
        raise UnsupportedSourceFormatError(
            f"archive must be extracted before processing: {source.path}"
        )
    if source.is_osm or source.extension in OSM_EXTENSIONS:
        _stream_osm(source, callback)
        return
    _stream_tabular(
        source,
        callback,
        chunk_size=chunk_size,
        assume_crs=assume_crs,
    )


__all__ = ["FeatureCallback", "RawFeature", "stream_source"]
