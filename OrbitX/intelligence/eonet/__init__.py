"""Reusable NASA EONET v3 contextual event integration for VIGIFEU DZ.

NASA EONET is a curated natural-event catalogue.  It is contextual information
for modules such as P01 FireFingerprint and P03 Alert Brain; it is not a
replacement for NASA FIRMS thermal detections and an open EONET event is not
proof that a fire is actively burning at retrieval time.
"""

from .api_connector import NasaEonetConnector
from .exceptions import (
    EonetConnectionError,
    EonetError,
    EonetHTTPError,
    EonetStorageError,
    EonetTimeoutError,
    EonetValidationError,
    InvalidEonetDateRangeError,
    InvalidEonetResponseError,
)
from .geometry import ALGERIA_BBOX, BoundingBox
from .schemas import EonetRetrievalResult
from .service import EonetService
from .settings import BOUNDARY_NOTE, EonetConfig
from .storage import EonetStore

__all__ = [
    "ALGERIA_BBOX",
    "BOUNDARY_NOTE",
    "BoundingBox",
    "EonetConfig",
    "EonetConnectionError",
    "EonetError",
    "EonetHTTPError",
    "EonetRetrievalResult",
    "EonetService",
    "EonetStorageError",
    "EonetStore",
    "EonetTimeoutError",
    "EonetValidationError",
    "InvalidEonetDateRangeError",
    "InvalidEonetResponseError",
    "NasaEonetConnector",
]
