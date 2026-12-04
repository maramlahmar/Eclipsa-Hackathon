"""Read, validate and normalise ERA5 GRIB fields.

The loader deliberately keeps GRIB decoding (``xarray`` + ``cfgrib``) optional
at import time. This keeps the rest of the weather package usable when the GRIB
dependencies are not installed.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from .exceptions import (
    EmptyGribError,
    Era5DependencyError,
    InvalidGribError,
    InvalidGridError,
    InvalidTimeAxisError,
    MissingVariablesError,
    MultiplePeriodsError,
    NoWeatherValuesError,
    PeriodMismatchError,
)
from .schemas import (
    GridDefinition,
    LoadStats,
    TemporalRange,
    ValueRange,
)
from .settings import (
    NORMALIZED_COLUMNS,
    REQUIRED_GRIB_VARIABLES,
    Era5Config,
    normalise_period,
)

_SENTINEL_ABS = 1e30


@dataclass(slots=True)
class LoadedEra5:
    """One normalised ERA5 table plus its quality metadata."""

    frame: pd.DataFrame
    stats: LoadStats
    period: str
    variables: list[str]
    grid: GridDefinition


class Era5GribLoader:
    """Decode ERA5 GRIB messages into a validated long-format table."""

    def __init__(self, config: Era5Config | None = None) -> None:
        self.config = config or Era5Config.from_env()

    # ------------------------------------------------------------------
    # GRIB opening
    # ------------------------------------------------------------------
    def load(
        self,
        path: Path | str,
        *,
        limit: int | None = None,
        period: str | None = None,
    ) -> LoadedEra5:
        """Open one GRIB file and normalise its weather fields.

        ``limit`` restricts the number of hourly timesteps (useful for a quick
        check). A limited run is marked partial and is never treated as current
        by the storage layer.
        """

        if limit is not None and limit <= 0:
            raise ValueError("limit must be a positive number of timesteps")

        xr = self._xarray()
        source = Path(path).expanduser().resolve()
        if not source.is_file():
            raise FileNotFoundError(source)

        try:
            instant = xr.open_dataset(
                source,
                engine="cfgrib",
                backend_kwargs={
                    "filter_by_keys": {"stepType": "instant"},
                    "indexpath": "",
                },
            )
            precipitation = xr.open_dataset(
                source,
                engine="cfgrib",
                backend_kwargs={
                    "filter_by_keys": {"shortName": "tp"},
                    "indexpath": "",
                },
            )
        except ImportError as exc:
            raise Era5DependencyError() from exc
        except Exception as exc:
            message = str(exc).lower()
            if "cfgrib" in message or "eccodes" in message:
                raise Era5DependencyError() from exc
            raise InvalidGribError(source, exc) from exc

        try:
            return self.normalize_datasets(
                instant,
                precipitation,
                limit=limit,
                period=period,
                source_path=source,
            )
        finally:
            instant.close()
            precipitation.close()

    @staticmethod
    def _xarray() -> Any:
        try:
            import xarray as xr
        except ImportError as exc:  # pragma: no cover - depends on environment
            raise Era5DependencyError() from exc
        return xr

    # ------------------------------------------------------------------
    # Normalisation (also used directly by tests)
    # ------------------------------------------------------------------
    def normalize_datasets(
        self,
        instant: Any,
        precipitation: Any,
        *,
        limit: int | None = None,
        period: str | None = None,
        source_path: Path | None = None,
    ) -> LoadedEra5:
        """Normalise already-opened xarray datasets.

        Splitting decoding from normalisation keeps the core logic testable
        without generating binary GRIB fixtures.
        """

        source_label = str(source_path) if source_path is not None else "<memory>"
        instant_vars = list(instant.data_vars)
        precip_vars = list(precipitation.data_vars)
        available = sorted(set(instant_vars) | set(precip_vars))

        missing = [name for name in ("t2m", "u10", "v10") if name not in instant_vars]
        if "tp" not in precip_vars:
            missing.append("tp")
        if missing:
            raise MissingVariablesError(missing, available)
        if not instant_vars and not precip_vars:
            raise EmptyGribError(Path(source_label))

        times = self._time_index(instant)
        original_timesteps = len(times)
        if limit is not None:
            if limit > original_timesteps:
                raise InvalidTimeAxisError(
                    f"limit={limit} exceeds the {original_timesteps} timesteps "
                    f"available in {source_label}"
                )
            times = times[:limit]

        latitude = self._axis(instant, "latitude")
        longitude = self._axis(instant, "longitude")
        grid = self._grid_definition(latitude, longitude)

        t2m = self._field(instant, "t2m", times, original_timesteps)
        u10 = self._field(instant, "u10", times, original_timesteps)
        v10 = self._field(instant, "v10", times, original_timesteps)

        temperature_c = self._to_celsius(t2m, instant["t2m"].attrs.get("units"))
        wind_speed, wind_direction = self._wind(u10, v10)
        precipitation_mm = self._precipitation(
            precipitation,
            times,
            grid,
            units=precipitation["tp"].attrs.get("units"),
        )

        # Orient both axes ascending so the row order is deterministic.
        if latitude[0] > latitude[-1]:
            latitude = latitude[::-1]
            temperature_c = temperature_c[:, ::-1, :]
            u10 = u10[:, ::-1, :]
            v10 = v10[:, ::-1, :]
            wind_speed = wind_speed[:, ::-1, :]
            wind_direction = wind_direction[:, ::-1, :]
            precipitation_mm = precipitation_mm[:, ::-1, :]
        if longitude[0] > longitude[-1]:
            longitude = longitude[::-1]
            temperature_c = temperature_c[:, :, ::-1]
            u10 = u10[:, :, ::-1]
            v10 = v10[:, :, ::-1]
            wind_speed = wind_speed[:, :, ::-1]
            wind_direction = wind_direction[:, :, ::-1]
            precipitation_mm = precipitation_mm[:, :, ::-1]

        grid = self._grid_definition(latitude, longitude)
        frame = self._build_frame(
            times=times,
            latitude=latitude,
            longitude=longitude,
            temperature_c=temperature_c,
            u10=u10,
            v10=v10,
            wind_speed=wind_speed,
            wind_direction=wind_direction,
            precipitation_mm=precipitation_mm,
        )
        if len(frame) == 0:
            raise NoWeatherValuesError()

        derived_period = self._derive_period(times)
        if period is not None:
            expected = normalise_period(period)
            if expected != derived_period:
                raise PeriodMismatchError(
                    f"explicit period {expected} does not match the GRIB contents "
                    f"({derived_period})"
                )
        stats = self._stats(
            frame=frame,
            times=times,
            grid=grid,
            partial=limit is not None and limit < original_timesteps,
            source_variables=[name for name in REQUIRED_GRIB_VARIABLES],
        )
        return LoadedEra5(
            frame=frame,
            stats=stats,
            period=derived_period,
            variables=list(REQUIRED_GRIB_VARIABLES),
            grid=grid,
        )

    # ------------------------------------------------------------------
    # Validation helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _time_index(instant: Any) -> pd.DatetimeIndex:
        if "time" not in instant.coords:
            raise InvalidTimeAxisError("GRIB file has no time coordinate")
        raw = np.asarray(instant["time"].values)
        if raw.size == 0:
            raise InvalidTimeAxisError("GRIB file has an empty time coordinate")
        index = pd.DatetimeIndex(raw)
        if index.tz is None:
            index = index.tz_localize("UTC")
        else:
            index = index.tz_convert("UTC")
        if index.has_duplicates:
            raise InvalidTimeAxisError("GRIB time coordinate contains duplicates")
        if not index.is_monotonic_increasing:
            raise InvalidTimeAxisError(
                "GRIB time coordinate is not sorted in increasing order"
            )
        if len(index) > 1:
            # Compare as timedeltas so the check works for any pandas datetime
            # resolution (pandas >= 3 defaults to microseconds, not nanoseconds).
            deltas = np.diff(index.values)
            if not np.all(deltas == np.timedelta64(1, "h")):
                raise InvalidTimeAxisError(
                    "GRIB time coordinate is not hourly; ERA5 ingestion expects "
                    "exactly one field per hour"
                )
        return index

    def _axis(self, dataset: Any, name: str) -> np.ndarray:
        if name not in dataset.coords:
            raise InvalidGridError(f"GRIB file has no {name} coordinate")
        values = np.asarray(dataset[name].values, dtype="float64")
        if values.ndim != 1 or values.size == 0:
            raise InvalidGridError(f"{name} coordinate must be one-dimensional")
        if not np.all(np.isfinite(values)):
            raise InvalidGridError(f"{name} coordinate contains non-finite values")
        limit = 90.0 if name == "latitude" else 180.0
        if np.any(np.abs(values) > limit):
            raise InvalidGridError(
                f"{name} values must be within -{limit:g}..{limit:g}"
            )
        if values.size > 1:
            diffs = np.abs(np.diff(values))
            if not np.allclose(diffs, diffs[0], atol=self.config.grid_tolerance_degrees):
                raise InvalidGridError(
                    f"{name} coordinate spacing is not regular"
                )
            if not np.isclose(
                diffs[0],
                self.config.grid_resolution_degrees,
                atol=self.config.grid_tolerance_degrees,
            ):
                raise InvalidGridError(
                    f"{name} resolution is {diffs[0]:g} degrees; expected "
                    f"{self.config.grid_resolution_degrees:g}"
                )
        return values

    def _grid_definition(
        self, latitude: np.ndarray, longitude: np.ndarray
    ) -> GridDefinition:
        resolution = float(self.config.grid_resolution_degrees)
        if latitude.size > 1:
            resolution = float(np.abs(np.diff(latitude))[0])
        return GridDefinition(
            nx=int(longitude.size),
            ny=int(latitude.size),
            resolution_degrees=resolution,
            min_latitude=float(np.min(latitude)),
            max_latitude=float(np.max(latitude)),
            min_longitude=float(np.min(longitude)),
            max_longitude=float(np.max(longitude)),
        )

    @staticmethod
    def _field(
        dataset: Any, name: str, times: pd.DatetimeIndex, original_timesteps: int
    ) -> np.ndarray:
        if name not in dataset.data_vars:
            raise MissingVariablesError([name], list(dataset.data_vars))
        field = dataset[name]
        expected = {"time", "latitude", "longitude"}
        if set(field.dims) != expected:
            field = field.transpose("time", "latitude", "longitude")
        values = np.asarray(field.values, dtype="float32")
        if values.shape[0] != original_timesteps:
            raise InvalidTimeAxisError(
                f"{name} has {values.shape[0]} timesteps but the time coordinate "
                f"has {original_timesteps}"
            )
        values = values[: len(times)]
        return Era5GribLoader._clean(values)

    @staticmethod
    def _clean(values: Any) -> np.ndarray:
        array = np.asarray(values, dtype="float32")
        array = np.where(np.abs(array) > _SENTINEL_ABS, np.nan, array)
        array = np.where(np.isfinite(array), array, np.nan)
        return array.astype("float32", copy=False)

    @staticmethod
    def _to_celsius(values: np.ndarray, units: object) -> np.ndarray:
        unit = str(units or "K").strip().lower()
        if unit in {"k", "kelvin"}:
            return (values - np.float32(273.15)).astype("float32")
        if unit in {"c", "degc", "celsius", "degrees celsius"}:
            return values.astype("float32")
        raise InvalidGribError(
            Path("<memory>"), f"unsupported temperature unit {units!r}"
        )

    @staticmethod
    def _wind(
        u10: np.ndarray, v10: np.ndarray
    ) -> tuple[np.ndarray, np.ndarray]:
        speed = np.hypot(u10, v10).astype("float32")
        direction = (
            (270.0 - np.degrees(np.arctan2(v10, u10))) % 360.0
        ).astype("float32")
        direction = np.where(speed > 0.0, direction, np.nan).astype("float32")
        return speed, direction

    def _precipitation(
        self,
        dataset: Any,
        times: pd.DatetimeIndex,
        grid: GridDefinition,
        *,
        units: object,
    ) -> np.ndarray:
        field = dataset["tp"]
        values = self._clean(np.asarray(field.values, dtype="float32"))
        dims = set(field.dims)
        if dims == {"time", "step", "latitude", "longitude"}:
            values = np.asarray(field.transpose(
                "time", "step", "latitude", "longitude"
            ).values, dtype="float32")
            values = self._clean(values)
        elif dims == {"time", "latitude", "longitude"}:
            values = values[:, None, :, :]
        else:
            raise InvalidGridError(
                "precipitation field must have time, step, latitude and longitude"
            )
        if values.shape[2:] != (grid.ny, grid.nx):
            raise InvalidGridError(
                "precipitation grid does not match the instantaneous fields"
            )

        if "valid_time" in dataset.coords:
            valid = np.asarray(dataset["valid_time"].values)
        else:
            valid = np.asarray(dataset["time"].values)[:, None] + np.asarray(
                dataset["step"].values
            )[None, :]
        valid = np.asarray(valid)
        if valid.ndim == 1:
            valid = valid[:, None]

        best: dict[pd.Timestamp, tuple[int, np.ndarray]] = {}
        for time_index in range(values.shape[0]):
            for step_index in range(values.shape[1]):
                stamp = pd.Timestamp(valid[time_index, step_index])
                if stamp.tzinfo is None:
                    stamp = stamp.tz_localize("UTC")
                else:
                    stamp = stamp.tz_convert("UTC")
                current = best.get(stamp)
                if current is None or step_index < current[0]:
                    best[stamp] = (step_index, values[time_index, step_index])

        result = np.full(
            (len(times), grid.ny, grid.nx), np.nan, dtype="float32"
        )
        for index, stamp in enumerate(times):
            item = best.get(pd.Timestamp(stamp))
            if item is not None:
                result[index] = item[1]
        return self._precipitation_to_mm(result, units)

    @staticmethod
    def _precipitation_to_mm(values: np.ndarray, units: object) -> np.ndarray:
        unit = str(units or "m").strip().lower()
        if unit in {"m", "metre", "meter", "metres", "meters"}:
            return (values * np.float32(1000.0)).astype("float32")
        if unit in {"mm", "millimetre", "millimeter", "millimetres", "millimeters"}:
            return values.astype("float32")
        if unit in {"kg m**-2", "kg m-2", "kg/m2", "kg m^-2"}:
            return values.astype("float32")
        raise InvalidGribError(
            Path("<memory>"), f"unsupported precipitation unit {units!r}"
        )

    @staticmethod
    def _build_frame(
        *,
        times: pd.DatetimeIndex,
        latitude: np.ndarray,
        longitude: np.ndarray,
        temperature_c: np.ndarray,
        u10: np.ndarray,
        v10: np.ndarray,
        wind_speed: np.ndarray,
        wind_direction: np.ndarray,
        precipitation_mm: np.ndarray,
    ) -> pd.DataFrame:
        lat_grid, lon_grid = np.meshgrid(latitude, longitude, indexing="ij")
        points = lat_grid.size
        return pd.DataFrame(
            {
                "timestamp_utc": times.repeat(points),
                "latitude": np.tile(lat_grid.ravel().astype("float32"), len(times)),
                "longitude": np.tile(lon_grid.ravel().astype("float32"), len(times)),
                "temperature_c": temperature_c.ravel(),
                "wind_u_ms": u10.ravel(),
                "wind_v_ms": v10.ravel(),
                "wind_speed_ms": wind_speed.ravel(),
                "wind_direction_degrees": wind_direction.ravel(),
                "precipitation_mm": precipitation_mm.ravel(),
            }
        )[list(NORMALIZED_COLUMNS)]

    @staticmethod
    def _derive_period(times: pd.DatetimeIndex) -> str:
        start = times[0]
        end = times[-1]
        if (start.year, start.month) != (end.year, end.month):
            raise MultiplePeriodsError(
                "one GRIB file spans more than one calendar month; split it "
                "before ingestion"
            )
        return f"{start.year:04d}-{start.month:02d}"

    def _stats(
        self,
        *,
        frame: pd.DataFrame,
        times: pd.DatetimeIndex,
        grid: GridDefinition,
        partial: bool,
        source_variables: list[str],
    ) -> LoadStats:
        numeric = [
            "temperature_c",
            "wind_u_ms",
            "wind_v_ms",
            "wind_speed_ms",
            "wind_direction_degrees",
            "precipitation_mm",
        ]
        missing: dict[str, int] = {}
        ranges: dict[str, ValueRange] = {}
        for name in numeric:
            series = frame[name]
            missing[name] = int(series.isna().sum())
            valid = series.dropna()
            if not valid.empty:
                ranges[name] = ValueRange(
                    min=float(valid.min()), max=float(valid.max())
                )
        if "temperature_c" not in ranges:
            raise NoWeatherValuesError()

        return LoadStats(
            timesteps=len(times),
            grid_points=grid.point_count,
            rows_written=int(len(frame)),
            is_partial=partial,
            variables=list(source_variables),
            missing_values=missing,
            value_ranges=ranges,
            negative_precipitation_values=int(
                (frame["precipitation_mm"] < 0).sum()
            ),
            temporal_range=TemporalRange(
                start_utc=times[0].to_pydatetime(),
                end_utc=times[-1].to_pydatetime(),
            ),
            grid=grid,
        )
