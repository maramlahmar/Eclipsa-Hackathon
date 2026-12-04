"""Geofabrik / OpenStreetMap context integration for VIGIFEU DZ.

The pipeline extracts mapped settlements, healthcare, emergency services,
forests, transport, water, protected areas and buildings from organizer-provided
Geofabrik extracts.  It preserves original geometry and OSM IDs, stores one
shared GeoPackage, and records ODbL attribution.  It does not treat mapped
infrastructure as proof of operational status or as an authorised UAV site.
"""

from .categories import (
    CATEGORIES,
    CATEGORY_BY_KEY,
    CATEGORY_BY_LAYER,
    MODULE_LAYERS,
    categories_for_module,
    classify_tags,
)
from .exceptions import (
    EmptySourceError,
    GeofabrikError,
    GeometryValidationError,
    OutputWriteError,
    SourceNotFoundError,
    SourceReadError,
    UnsupportedSourceFormatError,
)
from .geometry import (
    GeometryValidation,
    algeria_box,
    bounds_contain_algeria_bbox,
    bounds_intersect_algeria,
    intersects_algeria,
    validate_geometry,
)
from .schemas import (
    AuditResult,
    CategoryStats,
    LayerAudit,
    LayerMetadata,
    ModuleLayerIndex,
    ProcessingManifest,
    ProcessingResult,
    SourceFileAudit,
    ValidationSummary,
)
from .service import GeofabrikService
from .settings import (
    ALGERIA_BBOX,
    ALGERIA_BBOX_NOTE,
    ALGERIA_EQUAL_AREA_CRS,
    ATTRIBUTION,
    ATTRIBUTION_URL,
    COMPLETENESS_NOTE,
    DATA_SOURCE,
    GEOFABRIK_URL,
    GeofabrikConfig,
    LICENSE_NAME,
    LICENSE_URL,
)
from .storage import GeofabrikStore

__all__ = [
    "ALGERIA_BBOX",
    "ALGERIA_BBOX_NOTE",
    "ALGERIA_EQUAL_AREA_CRS",
    "ATTRIBUTION",
    "ATTRIBUTION_URL",
    "AuditResult",
    "CATEGORIES",
    "CATEGORY_BY_KEY",
    "CATEGORY_BY_LAYER",
    "COMPLETENESS_NOTE",
    "CategoryStats",
    "DATA_SOURCE",
    "EmptySourceError",
    "GEOFABRIK_URL",
    "GeofabrikConfig",
    "GeofabrikError",
    "GeofabrikService",
    "GeofabrikStore",
    "GeometryValidation",
    "GeometryValidationError",
    "LICENSE_NAME",
    "LICENSE_URL",
    "LayerAudit",
    "LayerMetadata",
    "MODULE_LAYERS",
    "ModuleLayerIndex",
    "OutputWriteError",
    "ProcessingManifest",
    "ProcessingResult",
    "SourceFileAudit",
    "SourceNotFoundError",
    "SourceReadError",
    "UnsupportedSourceFormatError",
    "ValidationSummary",
    "algeria_box",
    "bounds_contain_algeria_bbox",
    "bounds_intersect_algeria",
    "categories_for_module",
    "classify_tags",
    "intersects_algeria",
    "validate_geometry",
]
