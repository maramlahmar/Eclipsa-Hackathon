"""Reusable ERA5 GRIB ingestion service.

The service validates a raw GRIB file, writes a normalised weather table and
records provenance. It is intentionally independent from P01/P02/P04/P06
calculations and never turns the reanalysis into a forecast.
"""

from __future__ import annotations

from pathlib import Path

from .exceptions import RawFileNotFoundError
from .loader import Era5GribLoader
from .schemas import IngestionResult
from .settings import Era5Config, period_from_path
from .storage import Era5Store


class Era5IngestionService:
    """Normalise the raw ERA5 GRIB files shipped with the project."""

    def __init__(
        self,
        config: Era5Config | None = None,
        loader: Era5GribLoader | None = None,
        store: Era5Store | None = None,
    ) -> None:
        self.config = config or Era5Config.from_env()
        self.loader = loader or Era5GribLoader(config=self.config)
        self.store = store or Era5Store(config=self.config)

    def available_raw_files(self) -> list[Path]:
        """Return every raw GRIB file on disk."""

        return self.store.list_raw_files()

    def ingest(
        self,
        *,
        raw_path: Path | str | None = None,
        period: str | None = None,
        force: bool = False,
        limit: int | None = None,
    ) -> IngestionResult:
        raw_file = self.store.resolve_raw_file(explicit=raw_path, period=period)
        inferred_period = period or period_from_path(raw_file)
        raw_reference = (
            self.store.raw_reference(inferred_period, raw_file)
            if inferred_period is not None
            else None
        )

        if (
            limit is None
            and not force
            and inferred_period is not None
            and raw_reference is not None
            and self.store.is_current(inferred_period, raw_reference)
        ):
            metadata = self.store.load_metadata(inferred_period)
            assert metadata is not None
            return IngestionResult(
                period=metadata.period,
                skipped=True,
                timesteps=metadata.stats.timesteps,
                rows_written=metadata.stats.rows_written,
                variables=metadata.stats.variables,
                raw_path=raw_reference.path,
                processed_path=metadata.processed_file.path
                if metadata.processed_file
                else None,
                metadata_path=self.store.relative_path(
                    self.store.metadata_path(metadata.period)
                ),
            )

        loaded = self.loader.load(raw_file, limit=limit, period=period)
        resolved_period = loaded.period
        if raw_reference is None:
            raw_reference = self.store.raw_reference(resolved_period, raw_file)
        metadata = self.store.save_normalized(
            period=resolved_period,
            frame=loaded.frame,
            raw=raw_reference,
            stats=loaded.stats,
        )
        return IngestionResult(
            period=resolved_period,
            skipped=False,
            timesteps=loaded.stats.timesteps,
            rows_written=loaded.stats.rows_written,
            variables=loaded.stats.variables,
            raw_path=raw_reference.path,
            processed_path=metadata.processed_file.path
            if metadata.processed_file
            else None,
            metadata_path=self.store.relative_path(
                self.store.metadata_path(resolved_period)
            ),
        )

    def ingest_all(
        self,
        *,
        force: bool = False,
        limit: int | None = None,
    ) -> list[IngestionResult]:
        files = self.available_raw_files()
        if not files:
            raise RawFileNotFoundError(self.config.raw_root)
        return [
            self.ingest(raw_path=path, force=force, limit=limit) for path in files
        ]
