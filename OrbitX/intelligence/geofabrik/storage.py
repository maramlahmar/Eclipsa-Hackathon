"""Storage helpers for processed Geofabrik layers and provenance metadata."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .schemas import (
    CategoryStats,
    LayerMetadata,
    ModuleLayerIndex,
    ProcessingManifest,
)
from .settings import GeofabrikConfig


def utc_stamp(value: datetime | None = None) -> str:
    value = value or datetime.now(timezone.utc)
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def json_bytes(payload: Any) -> bytes:
    return (
        json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    ).encode("utf-8")


class GeofabrikStore:
    """Write processed outputs without touching organizer source files."""

    def __init__(self, config: GeofabrikConfig) -> None:
        self.config = config

    @property
    def data_root(self) -> Path:
        return self.config.data_root

    @property
    def source_root(self) -> Path:
        return self.config.effective_source_root

    @property
    def processed_root(self) -> Path:
        return self.config.effective_processed_root

    @property
    def gpkg_path(self) -> Path:
        return self.config.gpkg_path

    @property
    def metadata_root(self) -> Path:
        return self.processed_root / "metadata"

    @property
    def layer_metadata_root(self) -> Path:
        return self.metadata_root / "layers"

    @property
    def module_data_root(self) -> Path:
        return self.data_root / "03_MODULE_DATA"

    @property
    def audit_report_path(self) -> Path:
        return self.config.audit_report_path

    @property
    def source_documentation_path(self) -> Path:
        return self.data_root / "04_DOCUMENTATION" / "DATA_SOURCES" / "GEOFABRIK.md"

    @property
    def data_dictionary_path(self) -> Path:
        return (
            self.data_root
            / "04_DOCUMENTATION"
            / "DATA_DICTIONARY"
            / "GEOFABRIK_LAYERS.md"
        )

    @property
    def inventory_path(self) -> Path:
        return (
            self.data_root
            / "04_DOCUMENTATION"
            / "DATA_INVENTORY"
            / "GEOFABRIK.md"
        )

    def relative_path(self, path: Path) -> str:
        try:
            return path.resolve().relative_to(self.data_root.resolve()).as_posix()
        except ValueError:
            return str(path.resolve())

    def write_text(self, path: Path, content: str) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_name(path.name + ".tmp")
        temporary.write_text(content, encoding="utf-8")
        temporary.replace(path)
        return path

    def write_json(self, path: Path, payload: Any) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_name(path.name + ".tmp")
        temporary.write_bytes(json_bytes(payload))
        temporary.replace(path)
        return path

    def write_audit_report(self, markdown: str) -> Path:
        return self.write_text(self.audit_report_path, markdown)

    def write_source_documentation(self, markdown: str) -> Path:
        return self.write_text(self.source_documentation_path, markdown)

    def write_data_dictionary(self, markdown: str) -> Path:
        return self.write_text(self.data_dictionary_path, markdown)

    def write_inventory(self, markdown: str) -> Path:
        return self.write_text(self.inventory_path, markdown)

    def write_layer_metadata(self, metadata: LayerMetadata) -> Path:
        path = self.layer_metadata_root / f"{metadata.layer_name}.json"
        return self.write_json(path, metadata.model_dump(mode="json"))

    def write_manifest(self, manifest: ProcessingManifest) -> Path:
        timestamp = utc_stamp(manifest.generated_at_utc)
        payload = manifest.model_dump(mode="json")
        digest = hashlib.sha256(json_bytes(payload)).hexdigest()[:12]
        path = (
            self.metadata_root
            / f"processing_manifest_{timestamp}_{digest}.json"
        )
        written = self.write_json(path, payload)
        self.write_json(self.metadata_root / "latest_manifest.json", payload)
        return written

    def write_module_index(self, entries: list[ModuleLayerIndex]) -> Path:
        path = self.metadata_root / "module_layer_index.json"
        self.write_json(
            path,
            {
                "generated_at_utc": datetime.now(timezone.utc).isoformat(),
                "output_gpkg": self.relative_path(self.gpkg_path),
                "modules": [entry.model_dump(mode="json") for entry in entries],
                "notes": [
                    "All modules reference the same shared GeoPackage; no "
                    "duplicate layer copies are created.",
                    "An empty layer means no matching feature was extracted, "
                    "not proof that the real-world feature does not exist.",
                ],
            },
        )
        for entry in entries:
            module_path = (
                self.module_data_root / entry.module / "GEOFABRIK_LAYERS.json"
            )
            self.write_json(
                module_path,
                {
                    **entry.model_dump(mode="json"),
                    "output_gpkg": self.relative_path(self.gpkg_path),
                    "license": "ODbL 1.0",
                    "attribution": "© OpenStreetMap contributors",
                },
            )
        return path

    def temporary_gpkg_path(self, run_stamp: str) -> Path:
        return self.processed_root / f".{self.gpkg_path.stem}.{run_stamp}.tmp.gpkg"

    def promote_gpkg(self, temporary: Path) -> Path:
        """Atomically replace the deterministic processed GeoPackage."""

        target = self.gpkg_path
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary.replace(target)
        return target

    def stats_by_layer(
        self, stats: list[CategoryStats]
    ) -> dict[str, CategoryStats]:
        return {item.layer_name: item for item in stats}


__all__ = ["GeofabrikStore", "json_bytes", "utc_stamp"]
