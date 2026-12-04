"""Read, validate and normalise NASA FIRMS archive CSV files.

The loader keeps raw values intact on disk and produces a deterministic
DataFrame. Invalid rows are rejected with a reason instead of being silently
coerced; optional numeric fields become null, never zero.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from .exceptions import (
    EmptyRawFileError,
    MissingColumnsError,
    NoValidDetectionsError,
    UnknownProductError,
)
from .schemas import (
    BoundingBox,
    DateRange,
    FireProduct,
    LoadStats,
)
from .settings import (
    CONFIDENCE_CLASSES,
    FIRE_TYPE_LABELS,
    NORMALIZED_COLUMNS,
    REQUIRED_COLUMNS,
    UNKNOWN_FIRE_TYPE,
    VIIRS_CONFIDENCE_SCORES,
    FirmsConfig,
)


@dataclass(slots=True)
class LoadedDetections:
    """Validated detections plus the statistics from one load."""

    product: FireProduct
    frame: pd.DataFrame
    stats: LoadStats


class FirmsCsvLoader:
    """Validate and normalise one FIRMS archive CSV."""

    def __init__(self, config: FirmsConfig | None = None) -> None:
        self.config = config or FirmsConfig.from_env()

    def load(
        self,
        product: str | FireProduct,
        raw_path: Path | str,
        *,
        limit: int | None = None,
    ) -> LoadedDetections:
        product = self._coerce_product(product)
        spec = self.config.product_spec(product.value)
        path = Path(raw_path)
        frame = self._read(path, limit=limit)
        rows_read = len(frame)

        latitude = pd.to_numeric(frame["latitude"], errors="coerce")
        longitude = pd.to_numeric(frame["longitude"], errors="coerce")
        valid_coordinates = (
            latitude.between(-90.0, 90.0) & longitude.between(-180.0, 180.0)
        )

        acquisition_date = pd.to_datetime(
            frame["acq_date"], format="%Y-%m-%d", errors="coerce", utc=True
        )
        time_raw = frame["acq_time"].astype(str).str.strip()
        valid_time_format = time_raw.str.fullmatch(r"\d{1,4}").fillna(False)
        time_normalised = time_raw.str.zfill(4)
        hours = pd.to_numeric(time_normalised.str[0:2], errors="coerce")
        minutes = pd.to_numeric(time_normalised.str[2:4], errors="coerce")
        valid_time = (
            valid_time_format
            & hours.between(0, 23)
            & minutes.between(0, 59)
        )
        valid_datetime = acquisition_date.notna() & valid_time

        rejected_reasons = {
            "invalid_or_missing_coordinates": int((~valid_coordinates).sum()),
            "invalid_or_missing_acquisition_time": int(
                (valid_coordinates & ~valid_datetime).sum()
            ),
        }
        valid = valid_coordinates & valid_datetime
        rejected = int((~valid).sum())
        if rejected == rows_read:
            raise NoValidDetectionsError(path, rejected_reasons)

        frame = frame.loc[valid].copy()
        latitude = latitude.loc[valid]
        longitude = longitude.loc[valid]
        acquisition_date = acquisition_date.loc[valid]
        time_normalised = time_normalised.loc[valid]
        hours = hours.loc[valid]
        minutes = minutes.loc[valid]

        acquisition_datetime = (
            acquisition_date
            + pd.to_timedelta(hours, unit="h")
            + pd.to_timedelta(minutes, unit="m")
        )

        duplicates_removed = 0
        before_exact = len(frame)
        frame = frame.drop_duplicates().copy()
        duplicates_removed += before_exact - len(frame)

        index = frame.index
        latitude = latitude.loc[index]
        longitude = longitude.loc[index]
        acquisition_date = acquisition_date.loc[index]
        time_normalised = time_normalised.loc[index]
        acquisition_datetime = acquisition_datetime.loc[index]

        detection_ids = self._detection_ids(
            product=product,
            frame=frame,
            latitude=latitude,
            longitude=longitude,
            time_normalised=time_normalised,
        )
        frame = frame.assign(detection_id=detection_ids)
        before_id_dedupe = len(frame)
        frame = frame.drop_duplicates(subset="detection_id", keep="first").copy()
        duplicates_removed += before_id_dedupe - len(frame)

        final_index = frame.index
        latitude = latitude.loc[final_index]
        longitude = longitude.loc[final_index]
        acquisition_date = acquisition_date.loc[final_index]
        time_normalised = time_normalised.loc[final_index]
        acquisition_datetime = acquisition_datetime.loc[final_index]

        confidence_raw = frame["confidence"].astype(str).str.strip()
        confidence_score, confidence_class, unexpected_confidence = (
            self._normalise_confidence(confidence_raw, spec.confidence_scale)
        )

        fire_type_code = pd.to_numeric(frame["type"], errors="coerce")
        fire_type_label = pd.Series(
            [
                FIRE_TYPE_LABELS.get(int(value), UNKNOWN_FIRE_TYPE)
                if pd.notna(value)
                else UNKNOWN_FIRE_TYPE
                for value in fire_type_code
            ],
            index=frame.index,
            dtype="object",
        )
        is_vegetation_fire = fire_type_code.eq(0).fillna(False)

        normalised = pd.DataFrame(
            {
                "detection_id": frame["detection_id"],
                "product": product.value,
                "acq_datetime_utc": acquisition_datetime.dt.strftime(
                    "%Y-%m-%dT%H:%M:%SZ"
                ),
                "acq_date": frame["acq_date"].astype(str).str.strip(),
                "acq_time_utc": time_normalised,
                "latitude": latitude.astype(float),
                "longitude": longitude.astype(float),
                "satellite": frame["satellite"].astype(str).str.strip(),
                "instrument": frame["instrument"].astype(str).str.strip(),
                "confidence_raw": confidence_raw,
                "confidence_scale": spec.confidence_scale,
                "confidence_score": confidence_score,
                "confidence_class": confidence_class,
                "brightness_k": pd.to_numeric(frame["brightness"], errors="coerce"),
                "bright_t31_k": pd.to_numeric(frame["bright_t31"], errors="coerce"),
                "frp_mw": pd.to_numeric(frame["frp"], errors="coerce"),
                "scan_km": pd.to_numeric(frame["scan"], errors="coerce"),
                "track_km": pd.to_numeric(frame["track"], errors="coerce"),
                "daynight": frame["daynight"].astype(str).str.strip().str.upper(),
                "fire_type_code": fire_type_code.astype("Int64"),
                "fire_type_label": fire_type_label,
                "is_presumed_vegetation_fire": is_vegetation_fire.astype(bool),
                "firms_version": frame["version"].astype(str).str.strip(),
                "source_product": product.value,
            }
        )[list(NORMALIZED_COLUMNS)]
        normalised = normalised.sort_values(
            by=["acq_datetime_utc", "latitude", "longitude", "detection_id"],
            kind="mergesort",
        ).reset_index(drop=True)

        stats = LoadStats(
            rows_read=rows_read,
            rows_written=len(normalised),
            rows_rejected=rejected,
            duplicates_removed=duplicates_removed,
            is_partial=limit is not None,
            rejected_reasons={k: v for k, v in rejected_reasons.items() if v},
            date_range=DateRange(
                start=acquisition_date.min().date(),
                end=acquisition_date.max().date(),
            ),
            bounding_box=BoundingBox(
                min_latitude=float(latitude.min()),
                min_longitude=float(longitude.min()),
                max_latitude=float(latitude.max()),
                max_longitude=float(longitude.max()),
            ),
            confidence_class_counts={
                name: int((confidence_class == name).sum())
                for name in CONFIDENCE_CLASSES
            },
            daynight_counts={
                str(key): int(value)
                for key, value in normalised["daynight"].value_counts().items()
            },
            fire_type_counts={
                str(key): int(value)
                for key, value in fire_type_label.value_counts().items()
            },
            unexpected_confidence_values=unexpected_confidence,
        )
        return LoadedDetections(product=product, frame=normalised, stats=stats)

    @staticmethod
    def _coerce_product(product: str | FireProduct) -> FireProduct:
        if isinstance(product, FireProduct):
            return product
        try:
            return FireProduct(product)
        except ValueError as exc:
            raise UnknownProductError(str(product)) from exc

    @staticmethod
    def _read(path: Path, *, limit: int | None) -> pd.DataFrame:
        if not path.is_file():
            raise FileNotFoundError(path)
        try:
            frame = pd.read_csv(
                path,
                dtype=str,
                keep_default_na=False,
                na_filter=False,
                encoding="utf-8",
            )
        except pd.errors.EmptyDataError as exc:
            raise EmptyRawFileError(path) from exc
        if frame.empty:
            raise EmptyRawFileError(path)
        missing = [column for column in REQUIRED_COLUMNS if column not in frame.columns]
        if missing:
            raise MissingColumnsError(missing, path)
        if limit is not None:
            frame = frame.head(limit).copy()
        return frame

    @staticmethod
    def _detection_ids(
        *,
        product: FireProduct,
        frame: pd.DataFrame,
        latitude: pd.Series,
        longitude: pd.Series,
        time_normalised: pd.Series,
    ) -> list[str]:
        identifiers: list[str] = []
        for latitude_value, longitude_value, time_value, row in zip(
            latitude.to_numpy(),
            longitude.to_numpy(),
            time_normalised.to_numpy(),
            frame[
                [
                    "acq_date",
                    "satellite",
                    "instrument",
                    "brightness",
                    "frp",
                ]
            ].itertuples(index=False, name=None),
        ):
            date_value, satellite, instrument, brightness, frp = row
            key = (
                f"{product.value}|{date_value}|{time_value}|"
                f"{latitude_value:.5f}|{longitude_value:.5f}|"
                f"{satellite}|{instrument}|{brightness}|{frp}"
            )
            identifiers.append(hashlib.sha256(key.encode("utf-8")).hexdigest()[:16])
        return identifiers

    def _normalise_confidence(
        self,
        raw: pd.Series,
        scale: str,
    ) -> tuple[pd.Series, pd.Series, int]:
        nominal_min = self.config.modis_nominal_confidence_min
        high_min = self.config.modis_high_confidence_min
        score = pd.Series(np.nan, index=raw.index, dtype="float64")
        confidence_class = pd.Series("unknown", index=raw.index, dtype="object")
        unexpected = 0

        if scale == "modis_0_100":
            numeric = pd.to_numeric(raw, errors="coerce")
            valid = numeric.between(0.0, 100.0)
            score = numeric.where(valid)
            confidence_class = pd.Series(
                np.select(
                    [
                        ~valid,
                        numeric < nominal_min,
                        numeric < high_min,
                    ],
                    ["unknown", "low", "nominal"],
                    default="high",
                ),
                index=raw.index,
                dtype="object",
            )
            unexpected = int((~valid).sum())
            return score, confidence_class, unexpected

        lower = raw.str.lower()
        mapped = lower.map(VIIRS_CONFIDENCE_SCORES)
        confidence_class = lower.map(
            {"l": "low", "n": "nominal", "h": "high"}
        ).fillna("unknown")
        numeric = pd.to_numeric(raw, errors="coerce")
        numeric_fallback = mapped.isna() & numeric.between(0.0, 100.0)
        if bool(numeric_fallback.any()):
            mapped = mapped.where(~numeric_fallback, numeric)
            confidence_class = confidence_class.where(
                ~numeric_fallback,
                np.select(
                    [
                        numeric < nominal_min,
                        numeric < high_min,
                    ],
                    ["low", "nominal"],
                    default="high",
                ),
            )
        unexpected = int((mapped.isna() & ~numeric_fallback).sum())
        return mapped.astype("float64"), confidence_class, unexpected
