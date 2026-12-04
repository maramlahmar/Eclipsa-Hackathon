"""Storage for normalised ERA5 weather tables and their provenance.

The raw GRIB file is never modified. Each processed dataset is written as a
deterministic gzip CSV (stable gzip metadata, column order, row order and
numeric formatting) next to a JSON metadata file.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from .exceptions import MultipleRawFilesError, RawFileNotFoundError
from .schemas import (
    COLUMN_DEFINITIONS,
    DEFAULT_METADATA_NOTES,
    DatasetMetadata,
    LoadStats,
    ProcessedFileReference,
    RawFileReference,
)
from .settings import (
    COLUMN_FORMATS,
    NORMALIZED_COLUMNS,
    Era5Config,
    normalise_period,
    period_from_path,
)

_GRIB_SUFFIXES = {".grib", ".grb", ".grib2", ".grb2"}


def sha256_file(path: Path) -> str:
    """Return the SHA-256 of a file without loading it into memory."""

    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


class Era5Store:
    """Resolve raw GRIB files and write normalised ERA5 datasets."""

    def __init__(
        self,
        data_root: Path | str | None = None,
        config: Era5Config | None = None,
    ) -> None:
        if config is not None:
            self.config = config
        elif data_root is not None:
            self.config = Era5Config(data_root=Path(data_root).expanduser().resolve())
        else:
            self.config = Era5Config.from_env()
        self.data_root = self.config.data_root

    # ------------------------------------------------------------------
    # Paths
    # ------------------------------------------------------------------
    def raw_dir(self, period: str | None = None) -> Path:
        if period is None:
            return self.config.raw_root
        return self.config.raw_root / normalise_period(period)

    def processed_dir(self, period: str) -> Path:
        return self.config.processed_root / normalise_period(period)

    def normalized_path(self, period: str) -> Path:
        clean = normalise_period(period)
        return self.processed_dir(clean) / (
            f"era5_hourly_grid_{clean}_normalized.csv.gz"
        )

    def metadata_path(self, period: str) -> Path:
        clean = normalise_period(period)
        return self.processed_dir(clean) / (
            f"era5_hourly_grid_{clean}_metadata.json"
        )

    # ------------------------------------------------------------------
    # Raw files
    # ------------------------------------------------------------------
    def list_raw_files(self) -> list[Path]:
        root = self.config.raw_root
        if not root.is_dir():
            return []
        return sorted(
            path
            for path in root.rglob("*")
            if path.is_file() and path.suffix.lower() in _GRIB_SUFFIXES
        )

    def resolve_raw_file(
        self,
        *,
        explicit: Path | str | None = None,
        period: str | None = None,
    ) -> Path:
        if explicit is not None:
            path = Path(explicit).expanduser().resolve()
            if not path.is_file():
                raise FileNotFoundError(path)
            return path

        files = self.list_raw_files()
        if period is not None:
            clean = normalise_period(period)
            files = [path for path in files if period_from_path(path) == clean]
        if not files:
            raise RawFileNotFoundError(self.config.raw_root)
        if len(files) > 1:
            raise MultipleRawFilesError(files)
        return files[0]

    def raw_reference(self, period: str, path: Path) -> RawFileReference:
        resolved = path.resolve()
        stat = resolved.stat()
        return RawFileReference(
            path=self._relative(resolved),
            sha256=sha256_file(resolved),
            size_bytes=stat.st_size,
            modified_at_utc=datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc),
            period=normalise_period(period),
        )

    # ------------------------------------------------------------------
    # Metadata and freshness
    # ------------------------------------------------------------------
    def load_metadata(self, period: str) -> DatasetMetadata | None:
        path = self.metadata_path(period)
        if not path.is_file():
            return None
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            return DatasetMetadata.model_validate(payload)
        except (OSError, ValueError, TypeError):
            return None

    def is_current(self, period: str, raw: RawFileReference) -> bool:
        metadata = self.load_metadata(period)
        if metadata is None or metadata.processed_file is None:
            return False
        if metadata.stats.is_partial:
            return False
        if metadata.raw_file.sha256 != raw.sha256:
            return False
        processed_path = self.data_root / metadata.processed_file.path
        return (
            processed_path.is_file()
            and processed_path.stat().st_size == metadata.processed_file.size_bytes
        )

    # ------------------------------------------------------------------
    # Writing
    # ------------------------------------------------------------------
    def save_normalized(
        self,
        period: str,
        frame: pd.DataFrame,
        raw: RawFileReference,
        stats: LoadStats,
    ) -> DatasetMetadata:
        clean = normalise_period(period)
        directory = self.processed_dir(clean)
        directory.mkdir(parents=True, exist_ok=True)

        normalized_path = self.normalized_path(clean)
        self._write_gzip_csv(frame, normalized_path)

        generated_at = datetime.now(timezone.utc)
        processed = ProcessedFileReference(
            path=self._relative(normalized_path),
            sha256=sha256_file(normalized_path),
            size_bytes=normalized_path.stat().st_size,
            generated_at_utc=generated_at,
        )
        metadata = DatasetMetadata(
            period=clean,
            raw_file=raw,
            processed_file=processed,
            stats=stats,
            columns=list(COLUMN_DEFINITIONS),
            notes=list(DEFAULT_METADATA_NOTES),
            generated_at_utc=generated_at,
        )
        self._write_json(metadata.to_serializable_dict(), self.metadata_path(clean))
        return metadata

    def _write_gzip_csv(self, frame: pd.DataFrame, target: Path) -> None:
        directory = target.parent
        directory.mkdir(parents=True, exist_ok=True)
        handle = tempfile.NamedTemporaryFile(
            mode="wb", dir=directory, delete=False, suffix=".tmp"
        )
        temporary = Path(handle.name)
        try:
            with handle:
                with gzip.GzipFile(
                    fileobj=handle,
                    mode="wb",
                    compresslevel=self.config.gzip_compression_level,
                    mtime=0,
                    filename="",
                ) as compressed:
                    compressed.write(
                        (",".join(NORMALIZED_COLUMNS) + "\n").encode("ascii")
                    )
                    for start in range(0, len(frame), 100_000):
                        chunk = frame.iloc[start : start + 100_000]
                        lines: list[str] = []
                        for row in chunk.itertuples(index=False, name=None):
                            lines.append(self._format_row(row))
                        compressed.write(("\n".join(lines) + "\n").encode("ascii"))
            os.replace(temporary, target)
        finally:
            if temporary.exists():
                temporary.unlink()

    @staticmethod
    def _format_row(row: tuple[object, ...]) -> str:
        fields: list[str] = []
        for name, value in zip(NORMALIZED_COLUMNS, row):
            if name == "timestamp_utc":
                fields.append(pd.Timestamp(value).strftime("%Y-%m-%dT%H:%M:%SZ"))
                continue
            if value is None or pd.isna(value):
                fields.append("")
                continue
            template = COLUMN_FORMATS.get(name)
            fields.append((template or "%s") % value)
        return ",".join(fields)

    @staticmethod
    def _write_json(payload: dict[str, object], target: Path) -> None:
        directory = target.parent
        directory.mkdir(parents=True, exist_ok=True)
        handle = tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=directory,
            delete=False,
            suffix=".tmp",
        )
        temporary = Path(handle.name)
        try:
            with handle:
                json.dump(payload, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
            os.replace(temporary, target)
        finally:
            if temporary.exists():
                temporary.unlink()

    def _relative(self, path: Path) -> str:
        try:
            return path.resolve().relative_to(self.data_root.resolve()).as_posix()
        except ValueError:
            return path.resolve().as_posix()

    def relative_path(self, path: Path) -> str:
        """Return a path relative to the data root, using forward slashes."""

        return self._relative(path)
