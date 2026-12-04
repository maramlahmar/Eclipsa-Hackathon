"""Feature validation, classification, deduplication and layered output."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable, Mapping

import geopandas as gpd
import pandas as pd
import pyogrio
from shapely.geometry.base import BaseGeometry

from .categories import CategoryDefinition, classify_tags
from .geometry import intersects_algeria, validate_geometry
from .readers import RawFeature
from .schemas import CategoryStats
from .settings import (
    ATTRIBUTION,
    COMPLETENESS_NOTE,
    DATA_SOURCE,
    UNAVAILABLE_NOTE,
)


PROPERTY_COLUMNS = [
    "category",
    "osm_type",
    "osm_id",
    "osm_way_id",
    "name",
    "place",
    "amenity",
    "healthcare",
    "emergency",
    "landuse",
    "natural",
    "highway",
    "aeroway",
    "waterway",
    "water",
    "boundary",
    "leisure",
    "protect_class",
    "protection_title",
    "building",
    "fclass",
    "ref",
    "operator",
    "geometry_type",
    "geometry_repaired",
    "algeria_bbox_intersects",
    "source_layer",
    "source_file",
    "source_crs",
    "source_date",
    "osm_tags",
    "data_source",
    "processed_at_utc",
    "attribution",
]

TAG_COLUMNS = [
    "name",
    "place",
    "amenity",
    "healthcare",
    "emergency",
    "landuse",
    "natural",
    "highway",
    "aeroway",
    "waterway",
    "water",
    "boundary",
    "leisure",
    "protect_class",
    "protection_title",
    "building",
    "fclass",
    "ref",
    "operator",
]

GEOMETRY_FAMILY_HINTS = {
    "osm_nodes": "point",
    "osm_ways": "line",
    "osm_areas": "polygon",
}


def _text(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, float) and value != value:
        return None
    text = str(value).strip()
    return text or None


def _tags_json(tags: Mapping[str, Any]) -> str:
    cleaned: dict[str, Any] = {}
    for key, value in tags.items():
        if value is None:
            continue
        try:
            if value != value:  # NaN
                continue
        except Exception:
            pass
        cleaned[str(key)] = value
    return json.dumps(cleaned, ensure_ascii=False, sort_keys=True, default=str)


def _content_hash(geometry: BaseGeometry, tags: Mapping[str, Any]) -> str:
    payload = f"{geometry.wkb_hex}|{_tags_json(tags)}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


@dataclass(slots=True)
class _BufferedFeature:
    geometry: BaseGeometry
    properties: dict[str, Any]


class LayerSink:
    """Buffered, append-only writer for one logical category."""

    def __init__(
        self,
        category: CategoryDefinition,
        *,
        output_path: Path,
        chunk_size: int,
        processed_at_utc: datetime,
    ) -> None:
        self.category = category
        self.output_path = output_path
        self.chunk_size = max(1, chunk_size)
        self.processed_at_utc = processed_at_utc
        self._buffer: list[_BufferedFeature] = []
        self._seen: set[str] = set()
        self._seen_content: set[str] = set()
        self._written = False

        self.input_features = 0
        self.output_features = 0
        self.invalid_or_excluded = 0
        self.spatial_filtered_out = 0
        self.duplicates_removed = 0
        self.repaired_geometries = 0
        self.geometry_types: dict[str, int] = {}
        self.source_files: set[str] = set()
        self.source_layers: set[str] = set()
        self.source_crs: set[str] = set()

    def count_invalid(self) -> None:
        self.input_features += 1
        self.invalid_or_excluded += 1

    def add(
        self,
        raw: RawFeature,
        geometry: BaseGeometry,
        *,
        repaired: bool,
        inside_algeria: bool,
        source_date: str | None,
    ) -> None:
        self.input_features += 1
        if not inside_algeria:
            self.spatial_filtered_out += 1
            return

        content_key = _content_hash(geometry, raw.tags)
        key = (
            f"osm:{raw.osm_type or ''}:{raw.osm_id}"
            if raw.osm_id
            else f"content:{content_key}"
        )
        if key in self._seen or content_key in self._seen_content:
            self.duplicates_removed += 1
            return
        self._seen.add(key)
        self._seen_content.add(content_key)

        geometry_type = geometry.geom_type
        self.geometry_types[geometry_type] = (
            self.geometry_types.get(geometry_type, 0) + 1
        )
        if repaired:
            self.repaired_geometries += 1
        self.source_files.add(raw.source_file)
        self.source_layers.add(raw.source_layer)
        if raw.original_crs:
            self.source_crs.add(raw.original_crs)

        properties: dict[str, Any] = {
            "category": self.category.key,
            "osm_type": _text(raw.osm_type),
            "osm_id": _text(raw.osm_id),
            "osm_way_id": _text(raw.osm_way_id),
            "geometry_type": geometry_type,
            "geometry_repaired": bool(repaired),
            "algeria_bbox_intersects": bool(inside_algeria),
            "source_layer": raw.source_layer,
            "source_file": raw.source_file,
            "source_crs": raw.original_crs,
            "source_date": source_date,
            "osm_tags": _tags_json(raw.tags),
            "data_source": DATA_SOURCE,
            "processed_at_utc": self.processed_at_utc.isoformat(),
            "attribution": ATTRIBUTION,
        }
        for column in TAG_COLUMNS:
            properties[column] = _text(raw.tags.get(column))

        self._buffer.append(
            _BufferedFeature(geometry=geometry, properties=properties)
        )
        self.output_features += 1
        if len(self._buffer) >= self.chunk_size:
            self.flush()

    def flush(self) -> None:
        if not self._buffer:
            return
        records = [item.properties for item in self._buffer]
        geometries = [item.geometry for item in self._buffer]
        frame = gpd.GeoDataFrame(
            pd.DataFrame(records, columns=PROPERTY_COLUMNS),
            geometry=geometries,
            crs="EPSG:4326",
        )
        self.output_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            pyogrio.write_dataframe(
                frame,
                self.output_path,
                layer=self.category.layer_name,
                driver="GPKG",
                geometry_type="Unknown",
                append=self._written,
            )
        except Exception as exc:
            raise RuntimeError(
                f"could not write layer {self.category.layer_name}: {exc}"
            ) from exc
        self._written = True
        self._buffer.clear()

    def close(self) -> None:
        self.flush()

    @property
    def has_output(self) -> bool:
        return self.output_features > 0 and self._written

    def stats(self, *, output_path: str | None) -> CategoryStats:
        notes = list(self.category.notes)
        notes.append(COMPLETENESS_NOTE)
        if not self.has_output:
            notes.append(UNAVAILABLE_NOTE)
        return CategoryStats(
            category=self.category.key,
            layer_name=self.category.layer_name,
            title=self.category.title,
            description=self.category.description,
            target_modules=list(self.category.target_modules),
            input_features=self.input_features,
            output_features=self.output_features,
            invalid_or_excluded=self.invalid_or_excluded,
            spatial_filtered_out=self.spatial_filtered_out,
            duplicates_removed=self.duplicates_removed,
            repaired_geometries=self.repaired_geometries,
            geometry_types=dict(sorted(self.geometry_types.items())),
            source_files=sorted(self.source_files),
            source_layers=sorted(self.source_layers),
            source_crs=sorted(self.source_crs),
            output_path=output_path,
            available=self.has_output,
            notes=notes,
        )


class FeatureProcessor:
    """Consume raw features from any source and route them to layer sinks."""

    def __init__(
        self,
        categories: Iterable[CategoryDefinition],
        *,
        output_path: Path,
        chunk_size: int,
        algeria_only: bool = False,
        processed_at_utc: datetime,
        source_dates: Mapping[str, str | None] | None = None,
    ) -> None:
        self.categories = list(categories)
        self.category_by_key = {
            category.key: category for category in self.categories
        }
        self.algeria_only = algeria_only
        self.processed_at_utc = processed_at_utc
        self.source_dates = dict(source_dates or {})
        self.sinks = {
            category.key: LayerSink(
                category,
                output_path=output_path,
                chunk_size=chunk_size,
                processed_at_utc=processed_at_utc,
            )
            for category in self.categories
        }
        self.raw_features_seen = 0
        self.invalid_raw_features = 0

    def _matching_keys(
        self,
        tags: Mapping[str, Any],
        *,
        source_layer: str,
        geometry_family: str,
    ) -> list[str]:
        return [
            key
            for key in classify_tags(
                tags,
                source_layer=source_layer,
                geometry_family=geometry_family,
            )
            if key in self.sinks
        ]

    def _hint_family(self, raw: RawFeature) -> str | None:
        return GEOMETRY_FAMILY_HINTS.get(raw.source_layer)

    def consume(self, raw: RawFeature) -> None:
        self.raw_features_seen += 1
        hint = self._hint_family(raw)

        validation = validate_geometry(raw.geometry, repair=True)
        if not validation.is_valid or validation.geometry is None:
            self.invalid_raw_features += 1
            family = validation.family or hint
            if family:
                for key in self._matching_keys(
                    raw.tags,
                    source_layer=raw.source_layer,
                    geometry_family=family,
                ):
                    self.sinks[key].count_invalid()
            return

        family = validation.family
        if family is None:
            self.invalid_raw_features += 1
            return

        matching = self._matching_keys(
            raw.tags,
            source_layer=raw.source_layer,
            geometry_family=family,
        )
        if not matching:
            return

        inside_algeria = (
            intersects_algeria(validation.geometry)
            if self.algeria_only
            else True
        )
        source_date = self.source_dates.get(raw.source_file)
        for key in matching:
            self.sinks[key].add(
                raw,
                validation.geometry,
                repaired=validation.repaired,
                inside_algeria=inside_algeria,
                source_date=source_date,
            )

    def close(self) -> list[CategoryStats]:
        stats: list[CategoryStats] = []
        for key in [category.key for category in self.categories]:
            sink = self.sinks[key]
            sink.close()
            stats.append(
                sink.stats(
                    output_path=None,
                    # The caller fills relative paths after the temporary
                    # GeoPackage is promoted.
                )
            )
        return stats

    @property
    def total_input_features(self) -> int:
        return self.raw_features_seen

    @property
    def total_output_features(self) -> int:
        return sum(sink.output_features for sink in self.sinks.values())


__all__ = [
    "FeatureProcessor",
    "LayerSink",
    "PROPERTY_COLUMNS",
    "TAG_COLUMNS",
]
