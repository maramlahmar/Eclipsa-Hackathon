"""Exceptions raised by the NASA FIRMS fire-detection integration."""

from __future__ import annotations

from pathlib import Path


class FirmsError(Exception):
    """Base class for all NASA FIRMS integration errors."""


class UnknownProductError(FirmsError, ValueError):
    """The requested FIRMS product is not supported."""

    def __init__(self, product: str) -> None:
        self.product = product
        super().__init__(
            f"Unknown NASA FIRMS product {product!r}; expected one of "
            "MODIS, VIIRS_NOAA20, VIIRS_NOAA21, VIIRS_SNPP"
        )


class RawFileNotFoundError(FirmsError, FileNotFoundError):
    """No raw CSV file exists for the product."""

    def __init__(self, product: str, directory: Path) -> None:
        self.product = product
        self.directory = directory
        super().__init__(
            f"No raw CSV found for {product} in {directory}. "
            "Place the extracted NASA FIRMS archive file there first."
        )


class MultipleRawFilesError(FirmsError):
    """More than one raw CSV exists and no explicit file was selected."""

    def __init__(self, product: str, files: list[Path]) -> None:
        self.product = product
        self.files = files
        listing = ", ".join(path.name for path in files)
        super().__init__(
            f"Multiple raw CSV files found for {product}: {listing}. "
            "Pass one explicitly or keep a single archive file per folder."
        )


class MissingColumnsError(FirmsError):
    """The raw CSV is missing one or more required FIRMS columns."""

    def __init__(self, missing_columns: list[str], path: Path) -> None:
        self.missing_columns = missing_columns
        self.path = path
        super().__init__(
            f"{path.name} is missing required FIRMS column(s): "
            + ", ".join(sorted(missing_columns))
        )


class EmptyRawFileError(FirmsError):
    """The raw CSV contains no data rows."""

    def __init__(self, path: Path) -> None:
        self.path = path
        super().__init__(f"{path.name} contains no detection rows")


class NoValidDetectionsError(FirmsError):
    """Every row was rejected during validation."""

    def __init__(self, path: Path, rejected_reasons: dict[str, int]) -> None:
        self.path = path
        self.rejected_reasons = rejected_reasons
        super().__init__(
            f"{path.name} produced no valid detections; "
            f"rejected rows by reason: {rejected_reasons}"
        )
