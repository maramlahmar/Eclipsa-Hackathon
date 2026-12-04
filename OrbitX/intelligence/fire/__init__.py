"""NASA FIRMS fire-detection ingestion for VIGIFEU DZ.

This package validates the raw MODIS/VIIRS archive CSVs supplied with the
project, normalises their fields and stores deterministic processed outputs
with provenance metadata. It does not cluster detections or confirm wildfires.
"""

from .exceptions import (
    EmptyRawFileError,
    FirmsError,
    MissingColumnsError,
    MultipleRawFilesError,
    NoValidDetectionsError,
    RawFileNotFoundError,
    UnknownProductError,
)
from .loader import FirmsCsvLoader, LoadedDetections
from .organizer import (
    ALGERIA_REFERENCE_BBOX,
    ORGANIZER_COLUMNS,
    OrganizerFirmsValidator,
    OrganizerValidationResult,
    ValidatedFrame,
    write_validation_outputs,
)
from .schemas import (
    BoundingBox,
    ColumnDefinition,
    DatasetMetadata,
    DateRange,
    FireProduct,
    IngestionResult,
    LoadStats,
    ProcessedFileReference,
    RawFileReference,
)
from .service import FirmsIngestionService
from .settings import (
    ATTRIBUTION_NOTE,
    CONFIDENCE_NOTE,
    DATA_NATURE_NOTE,
    FORECAST_LIMITATION_NOTE,
    NORMALIZED_COLUMNS,
    PRODUCT_SPECS,
    FirmsConfig,
)
from .storage import FirmsStore

__all__ = [
    "ALGERIA_REFERENCE_BBOX",
    "ATTRIBUTION_NOTE",
    "BoundingBox",
    "CONFIDENCE_NOTE",
    "ColumnDefinition",
    "DATA_NATURE_NOTE",
    "DatasetMetadata",
    "DateRange",
    "EmptyRawFileError",
    "FORECAST_LIMITATION_NOTE",
    "FireProduct",
    "FirmsCsvLoader",
    "FirmsError",
    "FirmsConfig",
    "FirmsIngestionService",
    "FirmsStore",
    "IngestionResult",
    "LoadStats",
    "LoadedDetections",
    "MissingColumnsError",
    "MultipleRawFilesError",
    "NORMALIZED_COLUMNS",
    "NoValidDetectionsError",
    "ORGANIZER_COLUMNS",
    "OrganizerFirmsValidator",
    "OrganizerValidationResult",
    "PRODUCT_SPECS",
    "ProcessedFileReference",
    "RawFileNotFoundError",
    "RawFileReference",
    "UnknownProductError",
    "ValidatedFrame",
    "write_validation_outputs",
]
