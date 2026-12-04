"""Pydantic records for Geofabrik audit, processing and provenance."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .settings import DATA_SOURCE, LICENSE_NAME, LICENSE_URL


def _utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


class LayerAudit(BaseModel):
    """Read-only audit summary for one source layer."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    layer_name: str
    feature_count: int = Field(..., ge=0)
    geometry_types: dict[str, int] = Field(default_factory=dict)
    crs: str | None = None
    fields: list[str] = Field(default_factory=list)
    tag_fields: list[str] = Field(default_factory=list)
    total_bounds: tuple[float, float, float, float] | None = None
    bounds_intersect_algeria: bool | None = None
    bounds_contain_algeria_bbox: bool | None = None
    coverage_note: str | None = None
    audited_features: int = Field(default=0, ge=0)
    audit_sampled: bool = False
    invalid_geometry_count: int = Field(default=0, ge=0)
    invalid_coordinate_count: int = Field(default=0, ge=0)
    missing_geometry_count: int = Field(default=0, ge=0)
    duplicate_count: int = Field(default=0, ge=0)
    notes: list[str] = Field(default_factory=list)


class SourceFileAudit(BaseModel):
    """Audit summary for one source file."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    filename: str
    relative_path: str
    format: str
    size_bytes: int = Field(..., ge=0)
    sha256: str | None = None
    modified_at_utc: datetime | None = None
    source_date: str | None = None
    source_date_note: str | None = None
    is_archive: bool = False
    archive_members: list[str] = Field(default_factory=list)
    readable: bool = True
    error: str | None = None
    layers: list[LayerAudit] = Field(default_factory=list)

    @field_validator("modified_at_utc")
    @classmethod
    def _normalise_modified(cls, value: datetime | None) -> datetime | None:
        return _utc(value) if value is not None else None


class AuditResult(BaseModel):
    """Result of auditing a Geofabrik/OSM source root."""

    model_config = ConfigDict(extra="forbid")

    generated_at_utc: datetime
    source_root: str
    source_files: list[SourceFileAudit] = Field(default_factory=list)
    total_files: int = Field(default=0, ge=0)
    total_layers: int = Field(default=0, ge=0)
    no_files_found: bool = False
    checked_extensions: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    additional_download_required: bool = False
    recommended_source: str | None = None
    post_audit_download: dict[str, Any] | None = None
    report_path: str | None = None

    @field_validator("generated_at_utc")
    @classmethod
    def _normalise_generated(cls, value: datetime) -> datetime:
        return _utc(value)


class CategoryStats(BaseModel):
    """Counts and data-quality results for one extracted category."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    category: str
    layer_name: str
    title: str
    description: str
    target_modules: list[str] = Field(default_factory=list)
    input_features: int = Field(default=0, ge=0)
    output_features: int = Field(default=0, ge=0)
    invalid_or_excluded: int = Field(default=0, ge=0)
    spatial_filtered_out: int = Field(default=0, ge=0)
    duplicates_removed: int = Field(default=0, ge=0)
    repaired_geometries: int = Field(default=0, ge=0)
    geometry_types: dict[str, int] = Field(default_factory=dict)
    source_files: list[str] = Field(default_factory=list)
    source_layers: list[str] = Field(default_factory=list)
    source_crs: list[str] = Field(default_factory=list)
    output_path: str | None = None
    available: bool = False
    notes: list[str] = Field(default_factory=list)


class LayerMetadata(BaseModel):
    """Required provenance metadata for one processed layer."""

    model_config = ConfigDict(extra="forbid")

    layer_name: str
    category: str
    title: str
    description: str
    target_modules: list[str] = Field(default_factory=list)
    data_source: str = DATA_SOURCE
    original_filenames: list[str] = Field(default_factory=list)
    source_date: str | None = None
    source_date_note: str | None = None
    processing_date_utc: datetime
    original_crs: list[str] = Field(default_factory=list)
    output_crs: str = "EPSG:4326"
    metric_crs: str | None = None
    input_features: int = Field(default=0, ge=0)
    output_features: int = Field(default=0, ge=0)
    invalid_or_excluded: int = Field(default=0, ge=0)
    spatial_filtered_out: int = Field(default=0, ge=0)
    duplicates_removed: int = Field(default=0, ge=0)
    repaired_geometries: int = Field(default=0, ge=0)
    geometry_types: dict[str, int] = Field(default_factory=dict)
    relevant_osm_tags: list[str] = Field(default_factory=list)
    processing_operations: list[str] = Field(default_factory=list)
    license: str = LICENSE_NAME
    license_url: str = LICENSE_URL
    attribution: str = "© OpenStreetMap contributors"
    output_path: str | None = None
    output_format: str = "GeoPackage"
    notes: list[str] = Field(default_factory=list)

    @field_validator("processing_date_utc")
    @classmethod
    def _normalise_processing(cls, value: datetime) -> datetime:
        return _utc(value)


class ModuleLayerIndex(BaseModel):
    """Shared-layer references for one consuming module."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    module: str
    purpose: str
    layers: list[str] = Field(default_factory=list)
    unavailable_layers: list[str] = Field(default_factory=list)
    output_gpkg: str | None = None
    note: str | None = None


class ProcessingManifest(BaseModel):
    """Full provenance manifest for one processing run."""

    model_config = ConfigDict(extra="forbid")

    generated_at_utc: datetime
    source_files: list[SourceFileAudit] = Field(default_factory=list)
    output_gpkg: str
    output_sha256: str | None = None
    total_input_features: int = Field(default=0, ge=0)
    total_output_features: int = Field(default=0, ge=0)
    layers: list[CategoryStats] = Field(default_factory=list)
    unavailable_categories: list[str] = Field(default_factory=list)
    module_index: list[ModuleLayerIndex] = Field(default_factory=list)
    processing_operations: list[str] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    data_source: str = DATA_SOURCE
    license: str = LICENSE_NAME
    attribution: str = "© OpenStreetMap contributors"

    @field_validator("generated_at_utc")
    @classmethod
    def _normalise_generated(cls, value: datetime) -> datetime:
        return _utc(value)


class ProcessingResult(BaseModel):
    """Paths and summary returned by :class:`GeofabrikService.process`."""

    model_config = ConfigDict(extra="forbid")

    generated_at_utc: datetime
    source_files: list[str] = Field(default_factory=list)
    output_gpkg: str
    manifest_path: str
    layer_metadata_paths: list[str] = Field(default_factory=list)
    audit_report_path: str | None = None
    total_input_features: int = Field(default=0, ge=0)
    total_output_features: int = Field(default=0, ge=0)
    layers: list[CategoryStats] = Field(default_factory=list)
    unavailable_categories: list[str] = Field(default_factory=list)
    module_index_path: str | None = None
    notes: list[str] = Field(default_factory=list)

    @field_validator("generated_at_utc")
    @classmethod
    def _normalise_generated(cls, value: datetime) -> datetime:
        return _utc(value)


class ValidationSummary(BaseModel):
    """Small summary used by the validation script."""

    model_config = ConfigDict(extra="forbid")

    output_gpkg: str
    exists: bool
    layers: list[dict[str, Any]] = Field(default_factory=list)
    total_features: int = Field(default=0, ge=0)
    notes: list[str] = Field(default_factory=list)


__all__ = [
    "AuditResult",
    "CategoryStats",
    "LayerAudit",
    "LayerMetadata",
    "ModuleLayerIndex",
    "ProcessingManifest",
    "ProcessingResult",
    "SourceFileAudit",
    "ValidationSummary",
]
