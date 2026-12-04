"""Exceptions raised by the NASA EONET integration."""

from __future__ import annotations


class EonetError(Exception):
    """Base class for all NASA EONET integration errors."""


class EonetConnectionError(EonetError):
    """The EONET endpoint could not be reached."""


class EonetTimeoutError(EonetError):
    """The EONET request exceeded the configured timeout."""


class EonetHTTPError(EonetError):
    """EONET returned a non-success HTTP status."""

    def __init__(
        self,
        status_code: int,
        message: str,
        response_body: str | None = None,
    ) -> None:
        self.status_code = status_code
        self.response_body = response_body
        detail = f"NASA EONET returned HTTP {status_code}: {message}"
        if response_body:
            detail = f"{detail} | body: {response_body[:500]}"
        super().__init__(detail)


class InvalidEonetResponseError(EonetError):
    """The response is not a valid EONET v3 JSON response."""


class EonetValidationError(EonetError, ValueError):
    """A request parameter or normalized value is invalid."""


class InvalidEonetDateRangeError(EonetValidationError):
    """The requested start/end date range is invalid."""


class EonetStorageError(EonetError):
    """Raw or processed EONET data could not be stored safely."""
