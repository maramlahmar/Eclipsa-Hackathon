"""Markdown reports and source documentation for the Geofabrik pipeline."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

from .categories import CATEGORIES, MODULE_LAYERS
from .schemas import AuditResult, ProcessingResult
from .settings import (
    ALGERIA_BBOX_NOTE,
    ATTRIBUTION,
    ATTRIBUTION_URL,
    COMPLETENESS_NOTE,
    DATA_SOURCE,
    GEOFABRIK_URL,
    LICENSE_NAME,
    LICENSE_URL,
)


def format_bytes(value: int) -> str:
    if value < 1024:
        return f"{value} B"
    if value < 1024**2:
        return f"{value / 1024:.1f} KiB"
    if value < 1024**3:
        return f"{value / 1024**2:.1f} MiB"
    return f"{value / 1024**3:.2f} GiB"


def _table(headers: list[str], rows: Iterable[Iterable[object]]) -> str:
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    for row in rows:
        lines.append("| " + " | ".join(str(cell) for cell in row) + " |")
    return "\n".join(lines)


def render_audit_markdown(
    audit: AuditResult,
    *,
    report_path: str | None = None,
    expected_download_size_bytes: int | None = None,
) -> str:
    lines: list[str] = [
        "# Geofabrik / OpenStreetMap Audit",
        "",
        f"Generated: `{audit.generated_at_utc.isoformat()}`",
        "",
        "This report describes the files actually present in the repository. "
        "It does not claim that a missing file exists, and it does not invent "
        "feature counts.",
        "",
        "## Search scope",
        "",
        f"- Source root: `{audit.source_root}`",
        "- Checked extensions: "
        + ", ".join(f"`{item}`" for item in audit.checked_extensions),
        "- Original files are opened read-only. No source file is renamed, "
        "deleted or modified.",
        "",
    ]

    if audit.post_audit_download:
        provenance = audit.post_audit_download
        lines.extend(
            [
                "## Provenance update: post-audit download",
                "",
                "The initial audit found **no organizer-provided Geofabrik/OSM "
                "file**. After that audit, the following official Geofabrik "
                "extract was downloaded for pipeline verification. It is not "
                "organizer-provided data and must not be described as such.",
                "",
                _table(
                    ["Property", "Value"],
                    [
                        ["Download URL", provenance.get("download_url", "—")],
                        ["Downloaded (UTC)", provenance.get("downloaded_at_utc", "—")],
                        ["HTTP Last-Modified", provenance.get("http_last_modified", "—")],
                        ["ETag", provenance.get("etag", "—")],
                        ["Size", format_bytes(int(provenance.get("size_bytes", 0)))],
                        ["MD5", provenance.get("md5", "—")],
                        ["Expected MD5", provenance.get("md5_expected", "—")],
                        ["MD5 verified", provenance.get("md5_verified", "—")],
                    ],
                ),
                "",
            ]
        )

    if audit.no_files_found:
        lines.extend(
            [
                "## Executive finding",
                "",
                "**No organizer-provided Geofabrik/OpenStreetMap dataset was "
                "found.** The `data/01_RAW_DATA/06_GEOFABRIK/` directory "
                "contains only `.gitkeep`, and the repository history contains "
                "no `.osm.pbf`, `.osm`, `.gpkg`, `.shp`, `.geojson` or packed "
                "Geofabrik extract.",
                "",
                "Consequences:",
                "",
                "- Geographic coverage, CRS, layers, OSM tags, feature counts, "
                "invalid geometries, duplicates and Algeria completeness "
                "cannot be assessed from the supplied data.",
                "- No processed Geofabrik layer can be produced until an "
                "extract is added.",
                "- The extraction, validation, deduplication, storage, metadata "
                "and test pipeline is implemented independently of that "
                "missing input.",
                "",
            ]
        )

    if audit.source_files:
        lines.extend(
            [
                "## Discovered files",
                "",
                _table(
                    [
                        "File",
                        "Format",
                        "Size",
                        "SHA-256",
                        "Modified (UTC)",
                        "Readable",
                        "Layers",
                    ],
                    [
                        [
                            f"`{source.relative_path}`",
                            source.format,
                            format_bytes(source.size_bytes),
                            f"`{source.sha256[:16]}…`" if source.sha256 else "—",
                            source.modified_at_utc.isoformat()
                            if source.modified_at_utc
                            else "—",
                            "yes" if source.readable else "no",
                            len(source.layers),
                        ]
                        for source in audit.source_files
                    ],
                ),
                "",
            ]
        )
        for source in audit.source_files:
            lines.extend([f"### `{source.relative_path}`", ""])
            if source.error:
                lines.extend([f"**Read error:** {source.error}", ""])
            if source.is_archive:
                lines.extend(
                    [
                        "This is an archive. It is reported but not extracted "
                        "automatically. Extract it into the raw Geofabrik "
                        "directory before processing.",
                        "",
                        "Archive members:",
                        "",
                    ]
                )
                lines.extend(
                    [f"- `{member}`" for member in source.archive_members[:100]]
                )
                lines.append("")
                continue
            if not source.layers:
                lines.extend(["No readable layers were reported.", ""])
                continue
            for layer in source.layers:
                lines.extend(
                    [
                        f"#### Layer `{layer.layer_name}`",
                        "",
                        _table(
                            ["Property", "Value"],
                            [
                                ["Features", f"{layer.feature_count:,}"],
                                [
                                    "Geometry types",
                                    ", ".join(
                                        f"{key}: {value:,}"
                                        for key, value in layer.geometry_types.items()
                                    )
                                    or "none reported",
                                ],
                                ["CRS", layer.crs or "missing"],
                                [
                                    "Bounds",
                                    str(tuple(round(value, 5) for value in layer.total_bounds))
                                    if layer.total_bounds
                                    else "unavailable",
                                ],
                                [
                                    "Intersects Algeria bbox",
                                    str(layer.bounds_intersect_algeria),
                                ],
                                [
                                    "Contains Algeria bbox",
                                    str(layer.bounds_contain_algeria_bbox),
                                ],
                                ["Audited features", f"{layer.audited_features:,}"],
                                [
                                    "Audit sampled",
                                    "yes" if layer.audit_sampled else "no",
                                ],
                                [
                                    "Invalid geometries (sample/full)",
                                    f"{layer.invalid_geometry_count:,}",
                                ],
                                [
                                    "Invalid coordinates (sample/full)",
                                    f"{layer.invalid_coordinate_count:,}",
                                ],
                                [
                                    "Missing geometries (sample/full)",
                                    f"{layer.missing_geometry_count:,}",
                                ],
                                [
                                    "Duplicate features (sample/full)",
                                    f"{layer.duplicate_count:,}",
                                ],
                                [
                                    "Tag fields",
                                    ", ".join(layer.tag_fields[:30])
                                    if layer.tag_fields
                                    else "none reported",
                                ],
                            ],
                        ),
                        "",
                        f"Coverage: {layer.coverage_note}",
                        "",
                    ]
                )
                if layer.notes:
                    lines.extend([f"- {note}" for note in layer.notes])
                    lines.append("")

    lines.extend(
        [
            "## Requested feature categories",
            "",
            _table(
                ["Logical layer", "Requested OSM selection", "Status"],
                [
                    [
                        category.layer_name,
                        category.description,
                        "not assessable — no source file"
                        if audit.no_files_found
                        else "available for extraction",
                    ]
                    for category in CATEGORIES
                ],
            ),
            "",
            "## Coverage and data-quality conclusions",
            "",
            "- Exact national-boundary filtering is not claimed. The Algeria "
            "bounding box is only an initial spatial filter.",
            f"- {COMPLETENESS_NOTE}",
            "- A source layer bounds check can show bounding-box coverage, not "
            "complete OSM coverage of every Algerian commune.",
            "",
            "## Additional downloads",
            "",
        ]
    )

    if audit.no_files_found:
        size = (
            f" The current upstream file was `{format_bytes(expected_download_size_bytes)}` "
            "when checked on 2026-12-04."
            if expected_download_size_bytes
            else ""
        )
        lines.extend(
            [
                "**Yes.** Add an official Geofabrik Algeria extract before "
                "running real extraction:",
                "",
                f"- PBF: <{audit.recommended_source}>",
                f"- Source page: <{GEOFABRIK_URL}>",
                f"- Current upstream size check: {size}".rstrip(),
                "",
                "Place the extract under `data/01_RAW_DATA/06_GEOFABRIK/` without "
                "renaming or editing any organizer file, then run:",
                "",
                "```powershell",
                "python scripts/audit_geofabrik.py",
                "python scripts/process_geofabrik.py",
                "python scripts/validate_geofabrik.py",
                "```",
                "",
                "A Geofabrik `*-free.gpkg.zip` or `*-free.shp.zip` archive is "
                "also acceptable, but must be extracted first. The pipeline "
                "does not silently download or extract data.",
                "",
            ]
        )
    elif audit.post_audit_download:
        lines.extend(
            [
                "A download was necessary after the initial empty audit and "
                "was performed explicitly. See the provenance update above. "
                "The official PBF was checksum-verified before processing.",
                "",
            ]
        )
    else:
        lines.extend(
            [
                "No automatic download was performed. The supplied files were "
                "audited in place.",
                "",
            ]
        )

    lines.extend(
        [
            "## Licence and attribution",
            "",
            f"- Data source: {DATA_SOURCE}.",
            f"- Licence: {LICENSE_NAME} ({LICENSE_URL}).",
            f"- Attribution: {ATTRIBUTION} ({ATTRIBUTION_URL}).",
            "- Attribution must remain visible in project documentation and "
            "the future website.",
            "",
            "## Pipeline status",
            "",
            "Implemented and unit-tested components: source discovery, format "
            "and CRS inspection, OSM PBF/XML streaming, tabular GIS chunked "
            "reading, geometry validation/repair, exact duplicate removal, "
            "EPSG:4326 normalization, category extraction, GeoPackage output, "
            "per-layer provenance metadata, module layer index, and validation "
            "script.",
            "",
        ]
    )

    if report_path:
        lines.extend([f"Report path: `{report_path}`", ""])
    return "\n".join(lines)


def render_source_markdown() -> str:
    return f"""# Geofabrik / OpenStreetMap source

## Role in VIGIFEU DZ

Geofabrik publishes OpenStreetMap-derived extracts. This project uses them as
static geographical context for P01, P02, P04 and P05. They are not a wildfire
detection feed and do not replace NASA FIRMS or NASA EONET.

## Source

- Provider: Geofabrik GmbH
- Source page: <{GEOFABRIK_URL}>
- Expected Algeria extract:
  <https://download.geofabrik.de/africa/algeria/algeria-latest.osm.pbf>
- Data source: {DATA_SOURCE}
- Licence: {LICENSE_NAME}
- Licence text: {LICENSE_URL}
- Required attribution: **{ATTRIBUTION}**

## Raw-data location

Place supplied or downloaded source files under:

```text
data/01_RAW_DATA/06_GEOFABRIK/
```

Source files are immutable. Do not rename, overwrite or edit organizer files.
The pipeline reads `.osm.pbf`, `.osm`, `.gpkg`, `.shp` and `.geojson` files.
ZIP archives must be extracted first.

## Processed-data location

```text
data/02_PROCESSED_DATA/GEOSPATIAL/GEOFABRIK/
├── vigifeu_geofabrik.gpkg
└── metadata/
    ├── layers/
    ├── latest_manifest.json
    ├── module_layer_index.json
    └── processing_manifest_*.json
```

One shared GeoPackage is used deliberately. Modules reference its layers rather
than creating duplicate copies.

## Commands

```powershell
python scripts/audit_geofabrik.py
python scripts/process_geofabrik.py
python scripts/validate_geofabrik.py
python -m pytest intelligence/geofabrik/tests -q
```

## Limitations

- {ALGERIA_BBOX_NOTE}
- {COMPLETENESS_NOTE}
- An airport, road or open mapped area is not an authorised UAV launch site.
- Exact national-boundary filtering is not implemented because no verified
  Algerian boundary dataset was supplied.
- OSM tags describe mapped objects, not operational status.
"""


def render_data_dictionary_markdown() -> str:
    rows = []
    for category in CATEGORIES:
        rows.append(
            [
                f"`{category.layer_name}`",
                category.description,
                ", ".join(category.target_modules),
                ", ".join(category.geometry_families),
            ]
        )
    module_rows = [
        [
            module,
            ", ".join(str(layer) for layer in entry["layers"]),  # type: ignore[index]
            str(entry["note"]),
        ]
        for module, entry in MODULE_LAYERS.items()
    ]
    return "\n".join(
        [
            "# Geofabrik processed layer dictionary",
            "",
            f"Data source: {DATA_SOURCE}. Licence: {LICENSE_NAME}. "
            f"Attribution: {ATTRIBUTION}.",
            "",
            "## Output layers",
            "",
            _table(
                ["Layer", "Description", "Target modules", "Geometry families"],
                rows,
            ),
            "",
            "All layers use EPSG:4326 longitude/latitude. Original Point, "
            "LineString, Polygon and MultiPolygon geometry is preserved. "
            "Mixed geometry families may share one GeoPackage layer with "
            "GeoPackage geometry type `Unknown`.",
            "",
            "## Common attributes",
            "",
            _table(
                ["Field", "Meaning"],
                [
                    ["category", "Logical extraction category"],
                    ["osm_type", "node, way or relation"],
                    ["osm_id", "Original OSM object ID"],
                    ["osm_way_id", "Original OSM way ID when available"],
                    ["name", "Mapped name"],
                    ["place / amenity / landuse / natural / highway / aeroway / waterway / boundary / leisure / building", "Selected normalized OSM tag value"],
                    ["fclass", "Geofabrik free-extract feature class when present"],
                    ["protect_class / protection_title", "Protected-area metadata when present"],
                    ["geometry_type", "Shapely geometry type"],
                    ["geometry_repaired", "True when make_valid changed the geometry"],
                    ["algeria_bbox_intersects", "Whether the geometry intersects the supplied Algeria bbox"],
                    ["source_layer", "Original layer or OSM object stream"],
                    ["source_file", "Relative source filename"],
                    ["source_crs", "Original CRS before EPSG:4326 normalization"],
                    ["source_date", "Source file modification timestamp, if known"],
                    ["osm_tags", "Complete preserved source tags as JSON text"],
                    ["data_source", "Geofabrik / OpenStreetMap"],
                    ["processed_at_utc", "Processing timestamp"],
                    ["attribution", "© OpenStreetMap contributors"],
                ],
            ),
            "",
            "## Module mapping",
            "",
            _table(["Module", "Shared layers", "Note"], module_rows),
            "",
            "## Important interpretation rules",
            "",
            f"- {ALGERIA_BBOX_NOTE}",
            f"- {COMPLETENESS_NOTE}",
            "- A mapped airfield is not an authorised UAV launch site.",
            "- Forest and vegetation layers are context, not a fire-risk model.",
            "- OSM data is community-maintained and may have positional or "
            "attribute error.",
            "",
        ]
    )


def render_inventory_markdown(
    result: ProcessingResult | None,
    *,
    generated_at: datetime | None = None,
) -> str:
    generated_at = generated_at or datetime.now(timezone.utc)
    lines = [
        "# Geofabrik data inventory",
        "",
        f"Generated: `{generated_at.isoformat()}`",
        "",
        f"Data source: {DATA_SOURCE}.",
        f"Licence: {LICENSE_NAME}. Attribution: {ATTRIBUTION}.",
        "",
    ]
    if result is None:
        lines.extend(
            [
                "No processing result is available. No processed Geofabrik "
                "layers exist yet.",
                "",
            ]
        )
        return "\n".join(lines)

    lines.extend(
        [
            f"Output GeoPackage: `{result.output_gpkg}`",
            "",
            f"- Source files processed: {len(result.source_files)}",
            f"- Total source features seen: {result.total_input_features:,}",
            f"- Total output features: {result.total_output_features:,}",
            "",
            "## Layers",
            "",
            _table(
                [
                    "Layer",
                    "Features",
                    "Geometry types",
                    "Invalid/excluded",
                    "Duplicates removed",
                    "Available",
                ],
                [
                    [
                        f"`{layer.layer_name}`",
                        f"{layer.output_features:,}",
                        ", ".join(
                            f"{key}: {value:,}"
                            for key, value in layer.geometry_types.items()
                        )
                        or "none",
                        f"{layer.invalid_or_excluded:,}",
                        f"{layer.duplicates_removed:,}",
                        "yes" if layer.available else "no",
                    ]
                    for layer in result.layers
                ],
            ),
            "",
            "## Unavailable or empty layers",
            "",
            ", ".join(f"`{name}`" for name in result.unavailable_categories)
            or "None.",
            "",
            "An empty layer means no matching feature was extracted. It does not "
            "prove absence of the real-world feature.",
            "",
            "## Retention",
            "",
            "- Original raw files remain immutable.",
            "- The processed GeoPackage is deterministic and atomically replaced.",
            "- Timestamped processing manifests preserve provenance of each run.",
            "- Layer metadata files record source, CRS, counts and quality flags.",
            "",
        ]
    )
    return "\n".join(lines)


__all__ = [
    "format_bytes",
    "render_audit_markdown",
    "render_data_dictionary_markdown",
    "render_inventory_markdown",
    "render_source_markdown",
]
