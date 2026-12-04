"""Exceptions raised by the NASA POWER weather integration."""

from __future__ import annotations


class NasaPowerError(Exception):
    """Base class for all NASA POWER integration errors."""


class NasaPowerConnectionError(NasaPowerError):
    """The NASA POWER endpoint could not be reached."""


class NasaPowerTimeoutError(NasaPowerError):
    """The NASA POWER request exceeded the configured timeout."""


class NasaPowerHTTPError(NasaPowerError):
    """NASA POWER returned a non-success HTTP status."""

    def __init__(
        self,
        status_code: int,
        message: str,
        response_body: str | None = None,
    ) -> None:
        self.status_code = status_code
        self.response_body = response_body
        detail = f"NASA POWER returned HTTP {status_code}: {message}"
        if response_body:
            detail = f"{detail} | body: {response_body[:500]}"
        super().__init__(detail)


class InvalidNasaPowerResponseError(NasaPowerError):
    """The response is not a valid NASA POWER JSON response."""


class MissingWeatherParametersError(InvalidNasaPowerResponseError):
    """One or more requested weather parameters are absent from the response."""

    def __init__(self, missing_parameters: list[str]) -> None:
        self.missing_parameters = missing_parameters
        super().__init__(
            "NASA POWER response is missing requested parameter(s): "
            + ", ".join(missing_parameters)
        )


class UnexpectedUnitsError(InvalidNasaPowerResponseError):
    """The API returned units that the normaliser does not understand."""

    def __init__(self, parameter: str, api_units: str, expected_units: list[str]) -> None:
        self.parameter = parameter
        self.api_units = api_units
        self.expected_units = expected_units
        super().__init__(
            f"Unexpected units for {parameter}: {api_units!r}; "
            f"expected one of {expected_units!r}"
        )


class NoWeatherObservationsError(InvalidNasaPowerResponseError):
    """The response contained no hourly observations."""


class InvalidDateRangeError(NasaPowerError, ValueError):
    """The requested date range is outside what NASA POWER can provide."""
