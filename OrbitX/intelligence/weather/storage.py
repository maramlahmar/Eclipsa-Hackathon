"""Raw and normalised storage for NASA POWER weather data.

Raw API responses and normalised series are written to separate trees.  Raw
files are never overwritten, and duplicate raw responses are de-duplicated
using a stable fingerprint that ignores volatile API processing-time metadata.
"""

from __future__ import annotations

import copy
import hashlib
import json
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .schemas import (
    GeoCoordinates,
    HistoricalDateRange,
    HourlyWeatherSeries,
    NasaPowerApiResponse,
    StoredDataReference,
)
from .settings import default_data_root


class NasaPowerWeatherStore:
    """Persist raw NASA POWER JSON and normalised weather series."""

    def __init__(self, data_root: Path | str | None = None) -> None:
        self.data_root = (
            Path(data_root).expanduser().resolve()
            if data_root is not None
            else default_data_root()
        )

    @property
    def raw_hourly_dir(self) -> Path:
        return (
            self.data_root
            / "01_RAW_DATA"
            / "04_WEATHER"
            / "NASA_POWER"
            / "HOURLY"
        )

    @property
    def processed_historical_dir(self) -> Path:
        return self.data_root / "02_PROCESSED_DATA" / "WEATHER" / "HISTORICAL"

    def save_raw_response(
        self, response: NasaPowerApiResponse
    ) -> StoredDataReference:
        """Preserve the exact API response body, de-duplicating identical data."""

        content = response.raw_text.encode("utf-8")
        dedupe_key = self._stable_payload_hash(response.payload)
        filename = self._filename(
            prefix="nasa_power_hourly",
            coordinates=response.coordinates,
            period=response.requested_period,
            retrieved_at=response.retrieved_at_utc,
            dedupe_key=dedupe_key,
        )
        return self._store_bytes(
            content=content,
            directory=self.raw_hourly_dir,
            filename=filename,
            kind="raw_json",
            dedupe_key=dedupe_key,
            key_builder=self._raw_file_key,
        )

    def save_normalized_series(
        self, series: HourlyWeatherSeries
    ) -> StoredDataReference:
        """Write the normalised series separately from the raw response."""

        serialised = series.to_serializable_dict()
        content = (
            json.dumps(serialised, ensure_ascii=False, indent=2) + "\n"
        ).encode("utf-8")
        dedupe_key = hashlib.sha256(content).hexdigest()
        filename = self._filename(
            prefix="nasa_power_hourly_normalized",
            coordinates=series.coordinates,
            period=series.source.requested_period,
            retrieved_at=series.retrieval.retrieved_at_utc,
            dedupe_key=dedupe_key,
        )
        return self._store_bytes(
            content=content,
            directory=self.processed_historical_dir,
            filename=filename,
            kind="normalized_json",
            dedupe_key=dedupe_key,
            key_builder=self._content_file_key,
        )

    def _store_bytes(
        self,
        content: bytes,
        directory: Path,
        filename: str,
        kind: str,
        dedupe_key: str,
        key_builder: Callable[[Path], str],
    ) -> StoredDataReference:
        existing = self._find_existing_by_key(
            directory=directory,
            dedupe_key=dedupe_key,
            key_builder=key_builder,
        )
        if existing is not None:
            existing_content = existing.read_bytes()
            return self._build_reference(
                existing,
                hashlib.sha256(existing_content).hexdigest(),
                len(existing_content),
                kind,
            )

        directory.mkdir(parents=True, exist_ok=True)
        target = directory / filename
        if target.exists():
            if key_builder(target) == dedupe_key:
                target_content = target.read_bytes()
                return self._build_reference(
                    target,
                    hashlib.sha256(target_content).hexdigest(),
                    len(target_content),
                    kind,
                )
            target = self._unique_path(target)

        with target.open("xb") as handle:
            handle.write(content)

        # Use the file's storage time so references are stable when the same
        # content is encountered again.  This is not the observation time.
        return self._build_reference(
            target,
            hashlib.sha256(content).hexdigest(),
            len(content),
            kind,
        )

    def _find_existing_by_key(
        self,
        directory: Path,
        dedupe_key: str,
        key_builder: Callable[[Path], str],
    ) -> Path | None:
        if not directory.exists():
            return None
        short_key = dedupe_key[:12]
        for candidate in directory.rglob(f"*_{short_key}.json"):
            try:
                if key_builder(candidate) == dedupe_key:
                    return candidate
            except OSError:
                continue
        return None

    @staticmethod
    def _raw_file_key(path: Path) -> str:
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError, UnicodeDecodeError):
            return ""
        if not isinstance(payload, dict):
            return ""
        return NasaPowerWeatherStore._stable_payload_hash(payload)

    @staticmethod
    def _content_file_key(path: Path) -> str:
        try:
            return hashlib.sha256(path.read_bytes()).hexdigest()
        except OSError:
            return ""

    @staticmethod
    def _stable_payload_hash(payload: dict[str, Any]) -> str:
        """Fingerprint the weather response, ignoring volatile timing metadata.

        NASA POWER includes a ``times`` block whose processing duration changes
        between requests even when the meteorological content is identical.
        Excluding it lets the store avoid writing near-duplicate raw files while
        still preserving the first exact response body.
        """

        stable_payload = copy.deepcopy(payload)
        stable_payload.pop("times", None)
        encoded = json.dumps(
            stable_payload,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        return hashlib.sha256(encoded).hexdigest()

    @staticmethod
    def _unique_path(path: Path) -> Path:
        stem = path.stem
        suffix = path.suffix
        for index in range(1, 1000):
            candidate = path.with_name(f"{stem}_{index}{suffix}")
            if not candidate.exists():
                return candidate
        raise RuntimeError(f"Could not allocate a unique file name for {path}")

    def _build_reference(
        self,
        path: Path,
        sha256: str,
        size_bytes: int,
        kind: str,
        stored_at: datetime | None = None,
    ) -> StoredDataReference:
        resolved = path.resolve()
        try:
            relative = resolved.relative_to(self.data_root).as_posix()
        except ValueError:
            relative = resolved.as_posix()

        if stored_at is None:
            stored_at = datetime.fromtimestamp(
                resolved.stat().st_mtime, tz=timezone.utc
            )

        return StoredDataReference(
            kind=kind,
            path=relative,
            sha256=sha256,
            size_bytes=size_bytes,
            stored_at_utc=stored_at,
        )

    @staticmethod
    def _filename(
        prefix: str,
        coordinates: GeoCoordinates,
        period: HistoricalDateRange,
        retrieved_at: datetime,
        dedupe_key: str,
    ) -> str:
        coordinate_tag = NasaPowerWeatherStore._coordinate_tag(coordinates)
        retrieved_tag = retrieved_at.astimezone(timezone.utc).strftime(
            "%Y%m%dT%H%M%SZ"
        )
        short_key = dedupe_key[:12]
        return (
            f"{prefix}_{coordinate_tag}_"
            f"{period.start.strftime('%Y%m%d')}_{period.end.strftime('%Y%m%d')}_"
            f"retrieved_{retrieved_tag}_{short_key}.json"
        )

    @staticmethod
    def _coordinate_tag(coordinates: GeoCoordinates) -> str:
        latitude = coordinates.latitude
        longitude = coordinates.longitude
        latitude_tag = (
            f"{abs(latitude):.6f}{'N' if latitude >= 0 else 'S'}"
        )
        longitude_tag = (
            f"{abs(longitude):.6f}{'E' if longitude >= 0 else 'W'}"
        )
        return f"lat{latitude_tag}_lon{longitude_tag}"
