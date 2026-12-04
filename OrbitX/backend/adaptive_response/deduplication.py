"""Stable fingerprints for suppressing duplicate P03 alerts."""
from __future__ import annotations

import hashlib
import json
from typing import Any


def alert_fingerprint(alert: dict[str, Any]) -> str:
    """Hash alert meaning, excluding generated IDs and timestamps."""
    stable = {
        key: value
        for key, value in alert.items()
        if key not in {"alert_id", "created_at_utc", "updated_at_utc", "fingerprint"}
    }
    canonical = json.dumps(stable, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
