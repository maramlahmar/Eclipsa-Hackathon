"""SQLite persistence for P03 incident states and alert history."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any


class StateManager:
    def __init__(self, db_path: str | Path = "data/03_OUTPUTS/p03_alerts.sqlite") -> None:
        self.db_path = str(db_path)
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path, timeout=10)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS incident_states (
                    incident_id TEXT PRIMARY KEY,
                    state_json TEXT NOT NULL,
                    updated_at_utc TEXT NOT NULL
                )
            """)
            connection.execute("""
                CREATE TABLE IF NOT EXISTS alerts (
                    alert_id TEXT PRIMARY KEY,
                    incident_id TEXT NOT NULL,
                    fingerprint TEXT NOT NULL UNIQUE,
                    payload_json TEXT NOT NULL,
                    acknowledged INTEGER NOT NULL DEFAULT 0
                )
            """)
            connection.commit()

    def get_incident_state(self, incident_id: str) -> dict[str, Any] | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT state_json FROM incident_states WHERE incident_id = ?",
                (incident_id,),
            ).fetchone()
        return json.loads(row["state_json"]) if row else None

    def save_incident_state(
        self, incident_id: str, state: dict[str, Any], updated_at_utc: str
    ) -> None:
        with self._connect() as connection:
            connection.execute(
                """INSERT INTO incident_states(incident_id, state_json, updated_at_utc)
                   VALUES (?, ?, ?)
                   ON CONFLICT(incident_id) DO UPDATE SET
                   state_json=excluded.state_json,
                   updated_at_utc=excluded.updated_at_utc""",
                (incident_id, json.dumps(state, sort_keys=True, default=str), updated_at_utc),
            )
            connection.commit()

    def save_alert(self, alert: dict[str, Any], fingerprint: str) -> bool:
        """Insert alert once. Returns False if this fingerprint already exists."""
        try:
            with self._connect() as connection:
                connection.execute(
                    """INSERT INTO alerts(alert_id, incident_id, fingerprint, payload_json)
                       VALUES (?, ?, ?, ?)""",
                    (
                        alert["alert_id"],
                        alert["incident_id"],
                        fingerprint,
                        json.dumps(alert, sort_keys=True, default=str),
                    ),
                )
                connection.commit()
            return True
        except sqlite3.IntegrityError:
            return False

    def list_alerts(self, incident_id: str | None = None) -> list[dict[str, Any]]:
        with self._connect() as connection:
            if incident_id:
                rows = connection.execute(
                    "SELECT payload_json, acknowledged FROM alerts WHERE incident_id=? ORDER BY rowid",
                    (incident_id,),
                ).fetchall()
            else:
                rows = connection.execute(
                    "SELECT payload_json, acknowledged FROM alerts ORDER BY rowid"
                ).fetchall()
        result = []
        for row in rows:
            item = json.loads(row["payload_json"])
            item["acknowledged"] = bool(row["acknowledged"])
            result.append(item)
        return result

    def acknowledge_alert(self, alert_id: str) -> bool:
        with self._connect() as connection:
            cursor = connection.execute(
                "UPDATE alerts SET acknowledged=1 WHERE alert_id=?",
                (alert_id,),
            )
            connection.commit()
        return cursor.rowcount > 0
