"""Reusable NASA FIRMS fire-detection ingestion service.

The service validates raw archive CSVs, writes normalised detections and
records provenance. It is intentionally independent from P01 clustering,
hypothesis scoring and incident creation.
"""

from __future__ import annotations

from pathlib import Path

from .exceptions import RawFileNotFoundError, UnknownProductError
from .loader import FirmsCsvLoader
from .schemas import FireProduct, IngestionResult
from .settings import FirmsConfig
from .storage import FirmsStore


class FirmsIngestionService:
    """Normalise the raw NASA FIRMS archive files shipped with the project."""

    def __init__(
        self,
        config: FirmsConfig | None = None,
        loader: FirmsCsvLoader | None = None,
        store: FirmsStore | None = None,
    ) -> None:
        self.config = config or FirmsConfig.from_env()
        self.loader = loader or FirmsCsvLoader(config=self.config)
        self.store = store or FirmsStore(config=self.config)

    @staticmethod
    def _coerce_product(product: str | FireProduct) -> FireProduct:
        if isinstance(product, FireProduct):
            return product
        try:
            return FireProduct(product)
        except ValueError as exc:
            raise UnknownProductError(str(product)) from exc

    def available_raw_files(self) -> dict[FireProduct, list[Path]]:
        """Return every product that has at least one raw CSV on disk."""

        available: dict[FireProduct, list[Path]] = {}
        for code in self.config.products:
            product = FireProduct(code)
            files = self.store.list_raw_files(product)
            if files:
                available[product] = files
        return available

    def ingest_product(
        self,
        product: str | FireProduct,
        *,
        raw_path: Path | str | None = None,
        force: bool = False,
        limit: int | None = None,
    ) -> IngestionResult:
        product = self._coerce_product(product)
        raw_file = self.store.resolve_raw_file(product, explicit=raw_path)
        raw_reference = self.store.raw_reference(product, raw_file)

        if not force and self.store.is_current(product, raw_reference):
            metadata = self.store.load_metadata(product)
            assert metadata is not None
            assert metadata.processed_file is not None
            return IngestionResult(
                product=product,
                skipped=True,
                rows_read=metadata.stats.rows_read,
                rows_written=metadata.stats.rows_written,
                rows_rejected=metadata.stats.rows_rejected,
                duplicates_removed=metadata.stats.duplicates_removed,
                raw_path=raw_reference.path,
                processed_path=metadata.processed_file.path,
                metadata_path=self.store.relative_path(
                    self.store.metadata_path(product)
                ),
            )

        loaded = self.loader.load(product, raw_file, limit=limit)
        metadata = self.store.save_normalized(
            product=product,
            frame=loaded.frame,
            raw=raw_reference,
            stats=loaded.stats,
        )
        return IngestionResult(
            product=product,
            skipped=False,
            rows_read=loaded.stats.rows_read,
            rows_written=loaded.stats.rows_written,
            rows_rejected=loaded.stats.rows_rejected,
            duplicates_removed=loaded.stats.duplicates_removed,
            raw_path=raw_reference.path,
            processed_path=metadata.processed_file.path
            if metadata.processed_file
            else None,
            metadata_path=self.store.relative_path(self.store.metadata_path(product)),
        )

    def ingest_all(
        self,
        *,
        force: bool = False,
        limit: int | None = None,
    ) -> list[IngestionResult]:
        available = self.available_raw_files()
        if not available:
            raise RawFileNotFoundError("all products", self.config.raw_root)

        results: list[IngestionResult] = []
        for product in available:
            results.append(
                self.ingest_product(product, force=force, limit=limit)
            )
        return results
