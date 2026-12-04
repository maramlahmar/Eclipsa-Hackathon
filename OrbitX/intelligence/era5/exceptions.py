"""Typed exceptions for the ERA5 GRIB integration."""

from __future__ import annotations

from pathlib import Path


class Era5Error(Exception):
    """Base class for all ERA5 integration errors."""


class Era5DependencyError(Era5Error):
    """Raised when the optional GRIB reader dependencies are missing."""

    def __init__(self) -> None:
        super().__init__(
            "Reading GRIB files requires xarray, cfgrib and eccodes. "
            "Install them with: python -m pip install xarray cfgrib eccodes"
        )


class InvalidGribError(Era5Error):
    """Raised when a GRIB file cannot be opened or decoded."""

    def __init__(self, path: Path, reason: object) -> None:
        super().__init__(f"Could not decode GRIB file {path}: {reason}")


class EmptyGribError(Era5Error):
    """Raised when a GRIB file contains no usable weather fields."""

    def __init__(self, path: Path) -> None:
        super().__init__(f"GRIB file contains no usable weather fields: {path}")


class MissingVariablesError(Era5Error):
    """Raised when required GRIB variables are absent."""

    def __init__(self, missing: list[str], available: list[str]) -> None:
        self.missing = missing
        self.available = available
        super().__init__(
            "GRIB file is missing required variables: "
            + ", ".join(missing)
            + ". Available variables: "
            + (", ".join(available) if available else "(none)")
        )


class InvalidGridError(Era5Error):
    """Raised when the latitude/longitude grid is not a regular ERA5 grid."""


class InvalidTimeAxisError(Era5Error):
    """Raised when the time axis is missing, duplicated or not hourly."""


class MultiplePeriodsError(Era5Error):
    """Raised when one GRIB file spans more than one calendar month."""


class PeriodMismatchError(Era5Error):
    """Raised when an explicit period disagrees with the GRIB contents."""


class RawFileNotFoundError(Era5Error):
    """Raised when no raw GRIB file can be found."""

    def __init__(self, path: Path) -> None:
        super().__init__(f"No ERA5 GRIB file found under {path}")


class MultipleRawFilesError(Era5Error):
    """Raised when several raw GRIB files exist and no input was specified."""

    def __init__(self, files: list[Path]) -> None:
        listing = "\n  ".join(str(path) for path in files)
        super().__init__(
            "More than one raw GRIB file was found. Pass one explicitly with "
            f"--input:\n  {listing}"
        )


class NoWeatherValuesError(Era5Error):
    """Raised when normalisation produces no usable rows."""

    def __init__(self) -> None:
        super().__init__("GRIB file produced no usable weather rows")
