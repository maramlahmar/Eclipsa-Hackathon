"""Storage for normalised NASA FIRMS detections and their provenance.

Raw archive CSVs are never modified. Each processed output is written as a
deterministic gzip CSV (stable gzip metadata, stable column order and sort
order) next to a JSON metadata file recording the raw file hash, row counts and
quality notes.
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
    DEFAULT_NOTES,
    DatasetMetadata,
    FireProduct,
    LoadStats,
    ProcessedFileReference,
    RawFileReference,
)
from .settings import FirmsConfig


def sha256_file(path: Path) -> str:
    """Return the SHA-256 of a file without loading it into memory."""

    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


class FirmsStore:
    """Resolve raw files and write normalised FIRMS datasets."""

    def __init__(
        self,
        data_root: Path | str | None = None,
        config: FirmsConfig | None = None,
    ) -> None:
        if config is not None:
            self.config = config
        elif data_root is not None:
            self.config = FirmsConfig(data_root=Path(data_root).expanduser().resolve())
        else:
            self.config = FirmsConfig.from_env()
        self.data_root = self.config.data_root

    def raw_dir(self, product: FireProduct) -> Path:
        return self.config.raw_root / self.config.product_spec(product.value).folder

    def processed_dir(self, product: FireProduct) -> Path:
        return self.config.processed_root / self.config.product_spec(product.value).folder

    def normalized_path(self, product: FireProduct) -> Path:
        return self.processed_dir(product) / (
            f"nasa_firms_{product.value.lower()}_normalized.csv.gz"
        )

    def metadata_path(self, product: FireProduct) -> Path:
        return self.processed_dir(product) / (
            f"nasa_firms_{product.value.lower()}_metadata.json"
        )

    def list_raw_files(self, product: FireProduct) -> list[Path]:
        directory = self.raw_dir(product)
        if not directory.is_dir():
            return []
        return sorted(
            path
            for path in directory.iterdir()
            if path.is_file() and path.suffix.lower() == ".csv"
        )

    def resolve_raw_file(
        self,
        product: FireProduct,
        explicit: Path | str | None = None,
    ) -> Path:
        if explicit is not None:
            path = Path(explicit).expanduser().resolve()
            if not path.is_file():
                raise FileNotFoundError(path)
            return path

        files = self.list_raw_files(product)
        if not files:
            raise RawFileNotFoundError(product.value, self.raw_dir(product))
        if len(files) > 1:
            raise MultipleRawFilesError(product.value, files)
        return files[0]

    def raw_reference(self, product: FireProduct, path: Path) -> RawFileReference:
        resolved = path.resolve()
        stat = resolved.stat()
        return RawFileReference(
            path=self._relative(resolved),
            sha256=sha256_file(resolved),
            size_bytes=stat.st_size,
            modified_at_utc=datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc),
            product=product,
        )

    def load_metadata(self, product: FireProduct) -> DatasetMetadata | None:
        path = self.metadata_path(product)
        if not path.is_file():
            return None
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            return DatasetMetadata.model_validate(payload)
        except (OSError, ValueError, TypeError):
            return None

    def is_current(self, product: FireProduct, raw: RawFileReference) -> bool:
        metadata = self.load_metadata(product)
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

    def save_normalized(
        self,
        product: FireProduct,
        frame: pd.DataFrame,
        raw: RawFileReference,
        stats: LoadStats,
    ) -> DatasetMetadata:
        spec = self.config.product_spec(product.value)
        directory = self.processed_dir(product)
        directory.mkdir(parents=True, exist_ok=True)

        normalized_path = self.normalized_path(product)
        self._write_gzip_csv(frame, normalized_path)

        generated_at = datetime.now(timezone.utc)
        processed_size = normalized_path.stat().st_size
        processed = ProcessedFileReference(
            path=self._relative(normalized_path),
            sha256=sha256_file(normalized_path),
            size_bytes=processed_size,
            generated_at_utc=generated_at,
        )

        metadata = DatasetMetadata(
            product=product,
            product_label=spec.label,
            confidence_scale=spec.confidence_scale,
            raw_file=raw,
            processed_file=processed,
            stats=stats,
            columns=list(COLUMN_DEFINITIONS),
            notes=list(DEFAULT_NOTES),
            generated_at_utc=generated_at,
        )
        self._write_json(metadata.to_serializable_dict(), self.metadata_path(product))
        return metadata

    def _relative(self, path: Path) -> str:
        try:
            return path.resolve().relative_to(self.data_root.resolve()).as_posix()
        except ValueError:
            return path.resolve().as_posix()

    def relative_path(self, path: Path) -> str:
        """Return a path relative to the data root, using forward slashes."""

        return self._relative(path)

    def _write_gzip_csv(self, frame: pd.DataFrame, target: Path) -> None:
        directory = target.parent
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
                    frame.to_csv(
                        compressed,
                        index=False,
                        lineterminator="\n",
                        na_rep="",
                    )
            os.replace(temporary, target)
        finally:
            if temporary.exists():
                temporary.unlink()

    @staticmethod
    def _write_json(payload: dict[str, object], target: Path) -> None:
        directory = target.parent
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
