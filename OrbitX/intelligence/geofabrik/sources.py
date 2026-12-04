"""Source discovery and format inspection for Geofabrik/OSM files."""

from __future__ import annotations

import hashlib
import zipfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import pyogrio

from .exceptions import SourceReadError
from .settings import OSM_EXTENSIONS, SOURCE_EXTENSIONS


GEOJSON_EXTENSIONS = {".geojson", ".json"}
TABULAR_GIS_EXTENSIONS = {".gpkg", ".shp", ".geojson", ".json"}
ARCHIVE_EXTENSIONS = {".zip"}
IGNORED_NAMES = {".gitkeep", ".gitignore", ".ds_store"}


@dataclass(frozen=True, slots=True)
class SourceFile:
    """A discovered source file, independent of whether it is readable."""

    path: Path
    relative_path: str
    format: str
    extension: str
    is_osm: bool
    is_archive: bool

    @property
    def filename(self) -> str:
        return self.path.name


def detect_format(path: Path) -> str:
    name = path.name.lower()
    suffix = path.suffix.lower()
    if name.endswith(".osm.pbf"):
        return "OSM PBF"
    if suffix == ".pbf":
        return "PBF"
    if suffix in {".osm", ".osh"}:
        return "OSM XML" if suffix == ".osm" else "OSM history XML"
    if suffix == ".gpkg":
        return "GeoPackage"
    if suffix == ".shp":
        return "ESRI Shapefile"
    if suffix == ".geojson":
        return "GeoJSON"
    if suffix == ".json":
        return "JSON/GeoJSON candidate"
    if suffix == ".zip":
        return "ZIP archive"
    return suffix.lstrip(".").upper() or "unknown"


def discover_source_files(
    root: Path,
    *,
    include_archives: bool = True,
    include_json: bool = True,
) -> list[SourceFile]:
    """Discover supported files below a source root without reading data."""

    root = Path(root).expanduser().resolve()
    if not root.exists() or not root.is_dir():
        return []

    discovered: list[SourceFile] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if path.name.lower() in IGNORED_NAMES or path.name.startswith("."):
            continue
        suffix = path.suffix.lower()
        name = path.name.lower()
        if suffix not in SOURCE_EXTENSIONS:
            continue
        if suffix in ARCHIVE_EXTENSIONS and not include_archives:
            continue
        if suffix in GEOJSON_EXTENSIONS and not include_json and suffix == ".json":
            continue
        relative = path.relative_to(root).as_posix()
        is_osm = suffix in OSM_EXTENSIONS or name.endswith(".osm.pbf")
        is_archive = suffix in ARCHIVE_EXTENSIONS
        discovered.append(
            SourceFile(
                path=path,
                relative_path=relative,
                format=detect_format(path),
                extension=suffix,
                is_osm=is_osm,
                is_archive=is_archive,
            )
        )
    return discovered


def file_sha256(path: Path, *, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while True:
            chunk = handle.read(chunk_size)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def file_modified_utc(path: Path) -> datetime | None:
    try:
        timestamp = path.stat().st_mtime
    except OSError:
        return None
    return datetime.fromtimestamp(timestamp, tz=timezone.utc)


def source_date_from_mtime(path: Path) -> tuple[str | None, str]:
    modified = file_modified_utc(path)
    if modified is None:
        return None, "Source date unavailable."
    return (
        modified.isoformat().replace("+00:00", "Z"),
        "File modification time only; it is not an authoritative Geofabrik publication date.",
    )


def archive_members(path: Path) -> list[str]:
    try:
        with zipfile.ZipFile(path) as archive:
            return archive.namelist()
    except (OSError, zipfile.BadZipFile):
        return []


def list_layers(path: Path) -> list[str]:
    """Return readable layer names for a source file."""

    try:
        layers = pyogrio.list_layers(path)
    except Exception as exc:  # pyogrio raises several GDAL-backed errors
        raise SourceReadError(f"could not list layers in {path}: {exc}") from exc
    return [str(layer[0]) for layer in layers]


def read_layer_info(
    path: Path,
    layer: str | None = None,
    *,
    force_feature_count: bool = True,
    force_total_bounds: bool = True,
) -> dict:
    try:
        return pyogrio.read_info(
            path,
            layer=layer,
            force_feature_count=force_feature_count,
            force_total_bounds=force_total_bounds,
        )
    except Exception as exc:
        raise SourceReadError(
            f"could not read metadata for {path}"
            f"{f' layer {layer}' if layer else ''}: {exc}"
        ) from exc


def looks_like_geojson(path: Path) -> bool:
    if path.suffix.lower() not in GEOJSON_EXTENSIONS:
        return False
    try:
        with path.open("rb") as handle:
            head = handle.read(4096).lstrip()
    except OSError:
        return False
    return head.startswith(b"{") and b"FeatureCollection" in head


__all__ = [
    "ARCHIVE_EXTENSIONS",
    "GEOJSON_EXTENSIONS",
    "SourceFile",
    "TABULAR_GIS_EXTENSIONS",
    "archive_members",
    "detect_format",
    "discover_source_files",
    "file_modified_utc",
    "file_sha256",
    "list_layers",
    "looks_like_geojson",
    "read_layer_info",
    "source_date_from_mtime",
]
