"""NASA EONET contextual event metadata connector.

The reusable implementation lives in :mod:`intelligence.eonet` so it can be
shared by P01, P03, scripts and future schedulers without coupling to FastAPI.
This module preserves the backend provider import path as a thin compatibility
shim; it does not contain a second connector implementation.

EONET is contextual information, not a replacement for NASA FIRMS thermal
detections. An open EONET event is not proof of active burning.
"""

from __future__ import annotations

import sys
from pathlib import Path

try:  # Normal repository-root import path.
    from intelligence.eonet import (  # noqa: F401
        ALGERIA_BBOX,
        BoundingBox,
        EonetConfig,
        EonetService,
        NasaEonetConnector,
    )
except ModuleNotFoundError:  # Running with ``backend/`` as the working directory.
    _REPOSITORY_ROOT = Path(__file__).resolve().parents[3]
    if str(_REPOSITORY_ROOT) not in sys.path:
        sys.path.insert(0, str(_REPOSITORY_ROOT))
    from intelligence.eonet import (  # noqa: F401
        ALGERIA_BBOX,
        BoundingBox,
        EonetConfig,
        EonetService,
        NasaEonetConnector,
    )

__all__ = [
    "ALGERIA_BBOX",
    "BoundingBox",
    "EonetConfig",
    "EonetService",
    "NasaEonetConnector",
]
