"""Domain exceptions for the Geofabrik / OpenStreetMap pipeline."""

from __future__ import annotations


class GeofabrikError(Exception):
    """Base class for all Geofabrik pipeline errors."""


class SourceNotFoundError(GeofabrikError):
    """Raised when no supported Geofabrik/OSM source file can be found."""


class UnsupportedSourceFormatError(GeofabrikError):
    """Raised when a source file format is recognised but cannot be read."""


class SourceReadError(GeofabrikError):
    """Raised when an existing source file cannot be read."""


class GeometryValidationError(GeofabrikError):
    """Raised for invalid processing configuration rather than bad data."""


class OutputWriteError(GeofabrikError):
    """Raised when a processed output cannot be written safely."""


class EmptySourceError(GeofabrikError):
    """Raised when processing is requested without any source files."""
