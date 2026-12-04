"""High-level audit, extraction and validation service for Geofabrik data."""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

import pyogrio

from .audit import audit_source_root
from .categories import (
    CATEGORIES,
    CATEGORY_BY_KEY,
    MODULE_LAYERS,
    CategoryDefinition,
)
from .exceptions import GeofabrikError
from .processing import FeatureProcessor
from .readers import stream_source
from .reporting import (
    render_audit_markdown,
    render_data_dictionary_markdown,
    render_inventory_markdown,
    render_source_markdown,
)
from .schemas import (
    AuditResult,
    CategoryStats,
    LayerMetadata,
    ModuleLayerIndex,
    ProcessingManifest,
    ProcessingResult,
    ValidationSummary,
)
from .settings import (
    ALGERIA_EQUAL_AREA_CRS,
    ATTRIBUTION,
    COMPLETENESS_NOTE,
    DATA_SOURCE,
    LICENSE_NAME,
    UNAVAILABLE_NOTE,
    GeofabrikConfig,
)
from .sources import discover_source_files, file_sha256
from .storage import GeofabrikStore, utc_stamp


SOURCES_PROCESSING_OPERATIONS = [
    "discovered source files read-only",
    "detected format, layers and original CRS with pyogrio",
    "streamed OSM PBF/XML with pyosmium or read tabular layers in bounded chunks",
    "normalized coordinates to EPSG:4326",
    "validated geometries and repaired invalid geometries with shapely.make_valid where possible",
    "excluded empty, unsupported or out-of-range geometries and recorded counts",
    "removed exact duplicate OSM IDs and exact geometry/tag duplicates",
    "classified features with declarative OSM tag and Geofabrik fclass rules",
    "preserved Point, LineString, Polygon and MultiPolygon geometry",
    "wrote one shared GeoPackage with geometry type Unknown for mixed layers",
    "wrote per-layer provenance metadata, processing manifest and module layer index",
    "applied ODbL attribution and source/licence metadata",
]


def _resolve_categories(categories: Iterable[str] | None) -> list[CategoryDefinition]:
    if categories is None:
        return list(CATEGORIES)
    selected: list[CategoryDefinition] = []
    seen: set[str] = set()
    for name in categories:
        category = CATEGORY_BY_KEY.get(name)
        if category is None:
            category = next(
                (item for item in CATEGORIES if item.layer_name == name),
                None,
            )
        if category is None:
            raise GeofabrikError(
                f"unknown Geofabrik category {name!r}; expected one of "
                f"{', '.join(item.key for item in CATEGORIES)}"
            )
        if category.key not in seen:
            selected.append(category)
            seen.add(category.key)
    return selected


def _empty_stats(categories: Iterable[CategoryDefinition]) -> list[CategoryStats]:
    return [
        CategoryStats(
            category=category.key,
            layer_name=category.layer_name,
            title=category.title,
            description=category.description,
            target_modules=list(category.target_modules),
            output_features=0,
            available=False,
            notes=[*category.notes, COMPLETENESS_NOTE, UNAVAILABLE_NOTE],
        )
        for category in categories
    ]


def _category_tag_names(category: CategoryDefinition) -> list[str]:
    names = {"osm_id", "osm_type", "osm_way_id", "name", "fclass"}
    for key, _ in category.tag_values:
        names.add(key)
    names.update(category.tag_present)
    names.update(category.tag_truthy)
    return sorted(names)


class GeofabrikService:
    """Audit, process and validate supplied Geofabrik/OpenStreetMap files."""

    def __init__(
        self,
        config: GeofabrikConfig | None = None,
        store: GeofabrikStore | None = None,
    ) -> None:
        self.config = config or GeofabrikConfig.from_env()
        self.store = store or GeofabrikStore(self.config)

    # ------------------------------------------------------------------
    # Audit
    # ------------------------------------------------------------------
    def audit(
        self,
        *,
        calculate_hash: bool = True,
        write_report: bool = True,
    ) -> AuditResult:
        result = audit_source_root(
            self.store.source_root,
            sample_limit=self.config.audit_sample_limit,
            calculate_hash=calculate_hash,
        )
        result.report_path = self.store.relative_path(self.store.audit_report_path)
        if write_report:
            self.store.write_audit_report(
                render_audit_markdown(
                    result,
                    report_path=result.report_path,
                    expected_download_size_bytes=302_388_281,
                )
            )
        return result

    # ------------------------------------------------------------------
    # Processing
    # ------------------------------------------------------------------
    def process(
        self,
        *,
        categories: Iterable[str] | None = None,
        algeria_only: bool = False,
        calculate_hash: bool = True,
        write_documentation: bool = True,
    ) -> ProcessingResult:
        selected = _resolve_categories(categories)
        audit_result = self.audit(calculate_hash=calculate_hash)
        sources = discover_source_files(self.store.source_root)
        audit_by_path = {
            item.relative_path: item for item in audit_result.source_files
        }
        readable_sources = [
            source
            for source in sources
            if not source.is_archive
            and (
                source.is_osm
                or (
                    audit_by_path.get(source.relative_path) is not None
                    and audit_by_path[source.relative_path].readable
                )
            )
        ]

        now = datetime.now(timezone.utc)
        source_dates = {
            item.relative_path: item.source_date
            for item in audit_result.source_files
        }
        read_errors: list[str] = []

        stats: list[CategoryStats]
        gpkg_created = False
        output_sha256: str | None = None
        temp_path = self.store.temporary_gpkg_path(utc_stamp(now))
        if temp_path.exists():
            temp_path.unlink()

        if readable_sources:
            processor = FeatureProcessor(
                selected,
                output_path=temp_path,
                chunk_size=self.config.chunk_size,
                algeria_only=algeria_only,
                processed_at_utc=now,
                source_dates=source_dates,
            )
            for source in readable_sources:
                try:
                    stream_source(
                        source,
                        processor.consume,
                        chunk_size=self.config.chunk_size,
                        assume_crs=self.config.assume_crs_when_missing,
                    )
                except Exception as exc:
                    read_errors.append(f"{source.relative_path}: {exc}")
            stats = processor.close()
            total_input = processor.total_input_features
            total_output = processor.total_output_features
            if total_output > 0:
                self.store.promote_gpkg(temp_path)
                gpkg_created = True
                output_sha256 = file_sha256(self.store.gpkg_path)
            elif temp_path.exists():
                temp_path.unlink()
        else:
            stats = _empty_stats(selected)
            total_input = 0
            total_output = 0

        output_rel = self.store.relative_path(self.store.gpkg_path)
        finalized_stats: list[CategoryStats] = []
        for stat in stats:
            finalized_stats.append(
                stat.model_copy(
                    update={
                        "output_path": output_rel if stat.available and gpkg_created else None,
                    }
                )
            )
        stats = finalized_stats
        unavailable = [stat.layer_name for stat in stats if not stat.available]

        notes = [
            "Source files are read-only; organizer files were not modified.",
            "OpenStreetMap data is community-maintained and may be incomplete "
            "or positionally inaccurate.",
            "Missing features are not proof that infrastructure does not exist.",
        ]
        if not readable_sources:
            notes.append(
                "No readable Geofabrik/OSM source file was available. No "
                "features were extracted and no GeoPackage was created."
            )
        if read_errors:
            notes.extend([f"Source read error: {error}" for error in read_errors])
        if algeria_only:
            notes.append(
                "Features outside the supplied Algeria bounding box were "
                "excluded. This is not exact national-boundary filtering."
            )

        module_entries = self._module_entries(
            stats,
            output_gpkg=output_rel if gpkg_created else None,
        )
        manifest = ProcessingManifest(
            generated_at_utc=now,
            source_files=audit_result.source_files,
            output_gpkg=output_rel,
            output_sha256=output_sha256,
            total_input_features=total_input,
            total_output_features=total_output,
            layers=stats,
            unavailable_categories=unavailable,
            module_index=module_entries,
            processing_operations=SOURCES_PROCESSING_OPERATIONS,
            notes=notes,
            data_source=DATA_SOURCE,
            license=LICENSE_NAME,
            attribution=ATTRIBUTION,
        )
        manifest_path = self.store.write_manifest(manifest)
        module_index_path = self.store.write_module_index(module_entries)

        layer_metadata_paths: list[str] = []
        for stat in stats:
            metadata = self._layer_metadata(
                stat,
                audit_result=audit_result,
                processing_date=now,
                output_gpkg=output_rel if gpkg_created else None,
            )
            metadata_path = self.store.write_layer_metadata(metadata)
            layer_metadata_paths.append(self.store.relative_path(metadata_path))

        result = ProcessingResult(
            generated_at_utc=now,
            source_files=[source.relative_path for source in readable_sources],
            output_gpkg=output_rel,
            manifest_path=self.store.relative_path(manifest_path),
            layer_metadata_paths=layer_metadata_paths,
            audit_report_path=self.store.relative_path(self.store.audit_report_path),
            total_input_features=total_input,
            total_output_features=total_output,
            layers=stats,
            unavailable_categories=unavailable,
            module_index_path=self.store.relative_path(module_index_path),
            notes=notes,
        )

        if write_documentation:
            self.store.write_source_documentation(render_source_markdown())
            self.store.write_data_dictionary(render_data_dictionary_markdown())
            self.store.write_inventory(
                render_inventory_markdown(result, generated_at=now)
            )

        return result

    # ------------------------------------------------------------------
    # Layer metadata and module index
    # ------------------------------------------------------------------
    def _layer_metadata(
        self,
        stat: CategoryStats,
        *,
        audit_result: AuditResult,
        processing_date: datetime,
        output_gpkg: str | None,
    ) -> LayerMetadata:
        category = CATEGORY_BY_KEY[stat.category]
        source_lookup = {
            item.relative_path: item for item in audit_result.source_files
        }
        source_dates = sorted(
            {
                source_lookup[path].source_date
                for path in stat.source_files
                if path in source_lookup and source_lookup[path].source_date
            }
        )
        notes = [*category.notes, COMPLETENESS_NOTE]
        if not stat.available:
            notes.append(UNAVAILABLE_NOTE)
        notes.append(
            "Feature counts are extraction counts, not evidence of complete "
            "real-world coverage."
        )
        return LayerMetadata(
            layer_name=stat.layer_name,
            category=stat.category,
            title=stat.title,
            description=stat.description,
            target_modules=stat.target_modules,
            original_filenames=sorted(
                Path(path).name for path in stat.source_files
            ),
            source_date=source_dates[0] if len(source_dates) == 1 else None,
            source_date_note=(
                "Derived from source file modification time(s); not an "
                "authoritative Geofabrik publication date."
                if source_dates
                else "No source date available."
            ),
            processing_date_utc=processing_date,
            original_crs=stat.source_crs,
            output_crs="EPSG:4326",
            metric_crs=ALGERIA_EQUAL_AREA_CRS,
            input_features=stat.input_features,
            output_features=stat.output_features,
            invalid_or_excluded=stat.invalid_or_excluded,
            spatial_filtered_out=stat.spatial_filtered_out,
            duplicates_removed=stat.duplicates_removed,
            repaired_geometries=stat.repaired_geometries,
            geometry_types=stat.geometry_types,
            relevant_osm_tags=_category_tag_names(category),
            processing_operations=SOURCES_PROCESSING_OPERATIONS,
            output_path=stat.output_path,
            output_format="GeoPackage",
            notes=notes,
        )

    @staticmethod
    def _module_entries(
        stats: list[CategoryStats],
        *,
        output_gpkg: str | None,
    ) -> list[ModuleLayerIndex]:
        available = {stat.layer_name for stat in stats if stat.available}
        entries: list[ModuleLayerIndex] = []
        for module, definition in MODULE_LAYERS.items():
            requested = list(definition["layers"])  # type: ignore[arg-type]
            entries.append(
                ModuleLayerIndex(
                    module=module,
                    purpose=str(definition["purpose"]),
                    layers=requested,
                    unavailable_layers=[
                        layer for layer in requested if layer not in available
                    ],
                    output_gpkg=output_gpkg,
                    note=str(definition["note"]),
                )
            )
        return entries

    # ------------------------------------------------------------------
    # Validation
    # ------------------------------------------------------------------
    def validate(self, *, sample_limit: int = 1000) -> ValidationSummary:
        path = self.store.gpkg_path
        if not path.exists():
            return ValidationSummary(
                output_gpkg=self.store.relative_path(path),
                exists=False,
                notes=["Processed GeoPackage does not exist."],
            )

        layers: list[dict[str, object]] = []
        total = 0
        try:
            for layer_name, _geometry_type in pyogrio.list_layers(path):
                info = pyogrio.read_info(
                    path,
                    layer=str(layer_name),
                    force_feature_count=True,
                    force_total_bounds=True,
                )
                feature_count = int(info.get("features") or 0)
                total += feature_count
                sample = pyogrio.read_dataframe(
                    path,
                    layer=str(layer_name),
                    max_features=sample_limit,
                )
                geometry_counts: dict[str, int] = {}
                for geometry in sample.geometry:
                    if geometry is None:
                        continue
                    key = geometry.geom_type
                    geometry_counts[key] = geometry_counts.get(key, 0) + 1
                bounds = info.get("total_bounds")
                layers.append(
                    {
                        "layer": str(layer_name),
                        "feature_count": feature_count,
                        "geometry_types": geometry_counts,
                        "crs": str(info.get("crs")) if info.get("crs") else None,
                        "fields": [str(field) for field in info.get("fields", [])],
                        "total_bounds": list(bounds) if bounds is not None else None,
                    }
                )
        except Exception as exc:
            return ValidationSummary(
                output_gpkg=self.store.relative_path(path),
                exists=True,
                layers=layers,
                total_features=total,
                notes=[f"Validation failed: {exc}"],
            )

        return ValidationSummary(
            output_gpkg=self.store.relative_path(path),
            exists=True,
            layers=layers,
            total_features=total,
            notes=[
                "Geometry-type counts are sampled from the first "
                f"{sample_limit:,} features per layer."
            ],
        )


__all__ = ["GeofabrikService"]
