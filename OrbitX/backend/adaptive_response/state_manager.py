"""SQLite persistence for P03 incident states and alert history."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any




class _SharedConn:
    """Context manager wrapper that does not close a shared in-memory connection."""
    def __init__(self, conn: sqlite3.Connection):
        self._conn = conn
    def __enter__(self):
        return self._conn
    def __exit__(self, exc_type, exc, tb):
        if exc_type is None:
            self._conn.commit()
        else:
            self._conn.rollback()
        return False
    def __getattr__(self, name):
        return getattr(self._conn, name)
def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class StateManager:
    def __init__(self, db_path: str | Path = "data/03_OUTPUTS/p03_alerts.sqlite") -> None:
        self.db_path = str(db_path)
        self._shared_conn: sqlite3.Connection | None = None
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        else:
            self._shared_conn = sqlite3.connect(self.db_path, timeout=10)
            self._shared_conn.row_factory = sqlite3.Row
        self._initialize()

    def _connect(self):
        if self._shared_conn is not None:
            return _SharedConn(self._shared_conn)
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
            connection.execute("""
                CREATE TABLE IF NOT EXISTS alert_events (
                    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    incident_id TEXT NOT NULL,
                    alert_id TEXT,
                    event_type TEXT NOT NULL,
                    fingerprint TEXT,
                    payload_json TEXT NOT NULL,
                    created_at_utc TEXT NOT NULL
                )
            """)
            # additive migrations for existing DBs
            cols = {r[1] for r in connection.execute("PRAGMA table_info(alerts)").fetchall()}
            if "acknowledged_at_utc" not in cols:
                connection.execute("ALTER TABLE alerts ADD COLUMN acknowledged_at_utc TEXT")
            if "acknowledged_by" not in cols:
                connection.execute("ALTER TABLE alerts ADD COLUMN acknowledged_by TEXT")
            if "status" not in cols:
                connection.execute("ALTER TABLE alerts ADD COLUMN status TEXT NOT NULL DEFAULT 'NEW'")
            if "updated_at_utc" not in cols:
                connection.execute("ALTER TABLE alerts ADD COLUMN updated_at_utc TEXT")
            connection.execute("""
                CREATE TABLE IF NOT EXISTS public_warnings (
                    warning_id TEXT PRIMARY KEY,
                    incident_id TEXT,
                    alert_id TEXT,
                    region TEXT,
                    message TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at_utc TEXT NOT NULL,
                    updated_at_utc TEXT NOT NULL,
                    approved_by TEXT,
                    approved_at_utc TEXT,
                    approval_note TEXT,
                    broadcast_by TEXT,
                    broadcast_at_utc TEXT,
                    channel TEXT,
                    provider_status TEXT,
                    delivery_status TEXT
                )
            """)
            connection.execute("""
                CREATE TABLE IF NOT EXISTS notification_events (
                    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    warning_id TEXT,
                    incident_id TEXT,
                    alert_id TEXT,
                    event_type TEXT NOT NULL,
                    actor TEXT,
                    payload_json TEXT NOT NULL,
                    created_at_utc TEXT NOT NULL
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

    def log_event(self, incident_id: str, event_type: str, payload: dict[str, Any], alert_id: str | None = None, fingerprint: str | None = None) -> None:
        with self._connect() as connection:
            connection.execute(
                """INSERT INTO alert_events(incident_id, alert_id, event_type, fingerprint, payload_json, created_at_utc)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (incident_id, alert_id, event_type, fingerprint, json.dumps(payload, sort_keys=True, default=str), _utc_now()),
            )
            connection.commit()

    def save_alert(self, alert: dict[str, Any], fingerprint: str) -> bool:
        """Insert alert once. Returns False if this fingerprint already exists."""
        now = _utc_now()
        payload = dict(alert)
        payload.setdefault("status", "NEW")
        payload.setdefault("acknowledged", False)
        try:
            with self._connect() as connection:
                connection.execute(
                    """INSERT INTO alerts(alert_id, incident_id, fingerprint, payload_json, acknowledged, status, updated_at_utc)
                       VALUES (?, ?, ?, ?, 0, ?, ?)""",
                    (
                        alert["alert_id"],
                        alert["incident_id"],
                        fingerprint,
                        json.dumps(payload, sort_keys=True, default=str),
                        str(payload.get("status") or "NEW"),
                        now,
                    ),
                )
                self._log_event_conn(connection, alert["incident_id"], "ALERT_CREATED", payload, alert_id=alert["alert_id"], fingerprint=fingerprint, created_at_utc=now)
                connection.commit()
            return True
        except sqlite3.IntegrityError:
            self.log_event(alert["incident_id"], "DUPLICATE_SUPPRESSED", {"fingerprint": fingerprint, "trigger": alert.get("trigger"), "severity": alert.get("severity")}, alert_id=alert.get("alert_id"), fingerprint=fingerprint)
            return False

    def _log_event_conn(self, connection: sqlite3.Connection, incident_id: str, event_type: str, payload: dict[str, Any], alert_id: str | None = None, fingerprint: str | None = None, created_at_utc: str | None = None) -> None:
        connection.execute(
            """INSERT INTO alert_events(incident_id, alert_id, event_type, fingerprint, payload_json, created_at_utc)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (incident_id, alert_id, event_type, fingerprint, json.dumps(payload, sort_keys=True, default=str), created_at_utc or _utc_now()),
        )

    def list_alerts(self, incident_id: str | None = None) -> list[dict[str, Any]]:
        with self._connect() as connection:
            if incident_id:
                rows = connection.execute(
                    "SELECT payload_json, acknowledged, status, acknowledged_at_utc, acknowledged_by, updated_at_utc FROM alerts WHERE incident_id=? ORDER BY rowid",
                    (incident_id,),
                ).fetchall()
            else:
                rows = connection.execute(
                    "SELECT payload_json, acknowledged, status, acknowledged_at_utc, acknowledged_by, updated_at_utc FROM alerts ORDER BY rowid"
                ).fetchall()
        result = []
        for row in rows:
            item = json.loads(row["payload_json"])
            item["acknowledged"] = bool(row["acknowledged"])
            if row["status"] is not None:
                item["status"] = row["status"]
            if row["acknowledged_at_utc"] is not None:
                item["acknowledged_at_utc"] = row["acknowledged_at_utc"]
            if row["acknowledged_by"] is not None:
                item["acknowledged_by"] = row["acknowledged_by"]
            if row["updated_at_utc"] is not None:
                item["updated_at_utc"] = row["updated_at_utc"]
            result.append(item)
        return result

    def get_alert(self, alert_id: str) -> dict[str, Any] | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT payload_json, acknowledged, status, acknowledged_at_utc, acknowledged_by, updated_at_utc FROM alerts WHERE alert_id=?",
                (alert_id,),
            ).fetchone()
        if not row:
            return None
        item = json.loads(row["payload_json"])
        item["acknowledged"] = bool(row["acknowledged"])
        if row["status"] is not None: item["status"] = row["status"]
        if row["acknowledged_at_utc"] is not None: item["acknowledged_at_utc"] = row["acknowledged_at_utc"]
        if row["acknowledged_by"] is not None: item["acknowledged_by"] = row["acknowledged_by"]
        if row["updated_at_utc"] is not None: item["updated_at_utc"] = row["updated_at_utc"]
        return item

    def list_events(self, incident_id: str | None = None, limit: int = 500) -> list[dict[str, Any]]:
        with self._connect() as connection:
            if incident_id:
                rows = connection.execute(
                    "SELECT event_id, incident_id, alert_id, event_type, fingerprint, payload_json, created_at_utc FROM alert_events WHERE incident_id=? ORDER BY event_id DESC LIMIT ?",
                    (incident_id, limit),
                ).fetchall()
            else:
                rows = connection.execute(
                    "SELECT event_id, incident_id, alert_id, event_type, fingerprint, payload_json, created_at_utc FROM alert_events ORDER BY event_id DESC LIMIT ?",
                    (limit,),
                ).fetchall()
        out = []
        for row in rows:
            out.append({
                "event_id": row["event_id"],
                "incident_id": row["incident_id"],
                "alert_id": row["alert_id"],
                "event_type": row["event_type"],
                "fingerprint": row["fingerprint"],
                "payload": json.loads(row["payload_json"]),
                "created_at_utc": row["created_at_utc"],
            })
        return out

    def acknowledge_alert(self, alert_id: str, actor: str = "EOC_OPERATOR") -> dict[str, Any] | None:
        now = _utc_now()
        with self._connect() as connection:
            cursor = connection.execute(
                "UPDATE alerts SET acknowledged=1, status='ACKNOWLEDGED', acknowledged_at_utc=?, acknowledged_by=?, updated_at_utc=? WHERE alert_id=?",
                (now, actor, now, alert_id),
            )
            if cursor.rowcount > 0:
                row = connection.execute("SELECT incident_id, payload_json FROM alerts WHERE alert_id=?", (alert_id,)).fetchone()
                if row:
                    payload = json.loads(row["payload_json"])
                    payload["acknowledged"] = True
                    payload["status"] = "ACKNOWLEDGED"
                    payload["acknowledged_at_utc"] = now
                    payload["acknowledged_by"] = actor
                    payload["updated_at_utc"] = now
                    connection.execute("UPDATE alerts SET payload_json=? WHERE alert_id=?", (json.dumps(payload, sort_keys=True, default=str), alert_id))
                    self._log_event_conn(connection, row["incident_id"], "ALERT_ACKNOWLEDGED", {"alert_id": alert_id, "actor": actor}, alert_id=alert_id, created_at_utc=now)
            connection.commit()
        return self.get_alert(alert_id) if cursor.rowcount > 0 else None

    # --- Public warning / coordination workflow (human approval required) ---
    def log_notification_event(self, event_type: str, payload: dict[str, Any], warning_id: str | None = None, incident_id: str | None = None, alert_id: str | None = None, actor: str | None = None) -> None:
        with self._connect() as connection:
            connection.execute(
                """INSERT INTO notification_events(warning_id, incident_id, alert_id, event_type, actor, payload_json, created_at_utc)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (warning_id, incident_id, alert_id, event_type, actor, json.dumps(payload, sort_keys=True, default=str), _utc_now()),
            )
            connection.commit()

    def list_public_warnings(self, incident_id: str | None = None, alert_id: str | None = None, limit: int = 200) -> list[dict[str, Any]]:
        q = "SELECT * FROM public_warnings"
        args: list[Any] = []
        where = []
        if incident_id:
            where.append("incident_id=?"); args.append(incident_id)
        if alert_id:
            where.append("alert_id=?"); args.append(alert_id)
        if where:
            q += " WHERE " + " AND ".join(where)
        q += " ORDER BY created_at_utc DESC LIMIT ?"
        args.append(max(0, min(limit, 1000)))
        with self._connect() as connection:
            rows = connection.execute(q, args).fetchall()
        return [dict(r) for r in rows]

    def get_public_warning(self, warning_id: str) -> dict[str, Any] | None:
        with self._connect() as connection:
            row = connection.execute("SELECT * FROM public_warnings WHERE warning_id=?", (warning_id,)).fetchone()
        return dict(row) if row else None

    def create_public_warning(self, payload: dict[str, Any]) -> dict[str, Any]:
        now = _utc_now()
        warning_id = str(payload.get("warning_id") or f"WARN-{int(datetime.now(timezone.utc).timestamp()*1000)}")
        item = {
            "warning_id": warning_id,
            "incident_id": payload.get("incident_id"),
            "alert_id": payload.get("alert_id"),
            "region": payload.get("region"),
            "message": str(payload.get("message") or ""),
            "status": "PENDING_APPROVAL",
            "created_at_utc": now,
            "updated_at_utc": now,
            "approved_by": None,
            "approved_at_utc": None,
            "approval_note": None,
            "broadcast_by": None,
            "broadcast_at_utc": None,
            "channel": str(payload.get("channel") or "INSTITUTIONAL_HANDOFF"),
            "provider_status": "NOT_CONFIGURED",
            "delivery_status": "NOT_SENT",
        }
        with self._connect() as connection:
            connection.execute(
                """INSERT INTO public_warnings(warning_id, incident_id, alert_id, region, message, status, created_at_utc, updated_at_utc, approved_by, approved_at_utc, approval_note, broadcast_by, broadcast_at_utc, channel, provider_status, delivery_status)
                   VALUES (:warning_id,:incident_id,:alert_id,:region,:message,:status,:created_at_utc,:updated_at_utc,:approved_by,:approved_at_utc,:approval_note,:broadcast_by,:broadcast_at_utc,:channel,:provider_status,:delivery_status)""",
                item,
            )
            connection.commit()
        self.log_notification_event("WARNING_DRAFT_CREATED", item, warning_id=warning_id, incident_id=item["incident_id"], alert_id=item["alert_id"], actor=payload.get("actor"))
        return item

    def approve_public_warning(self, warning_id: str, actor: str, note: str | None = None) -> dict[str, Any] | None:
        now = _utc_now()
        with self._connect() as connection:
            row = connection.execute("SELECT * FROM public_warnings WHERE warning_id=?", (warning_id,)).fetchone()
            if not row:
                return None
            if str(row["status"]) not in {"PENDING_APPROVAL", "DRAFT"}:
                return dict(row)
            connection.execute(
                "UPDATE public_warnings SET status='APPROVED', approved_by=?, approved_at_utc=?, approval_note=?, updated_at_utc=? WHERE warning_id=?",
                (actor, now, note, now, warning_id),
            )
            connection.commit()
        item = self.get_public_warning(warning_id)
        self.log_notification_event("WARNING_APPROVED", {"warning_id": warning_id, "actor": actor, "note": note}, warning_id=warning_id, incident_id=(item or {}).get("incident_id"), alert_id=(item or {}).get("alert_id"), actor=actor)
        return item

    def mark_warning_broadcast(self, warning_id: str, actor: str, channel: str | None = None) -> dict[str, Any]:
        # No SMS/provider integration configured: cannot actually send.
        now = _utc_now()
        item = self.get_public_warning(warning_id)
        if not item:
            return {"error": "not_found"}
        if item.get("status") != "APPROVED":
            return {"error": "approval_required", "item": item}
        with self._connect() as connection:
            connection.execute(
                "UPDATE public_warnings SET status='APPROVED', provider_status='NOT_CONFIGURED', delivery_status='NOT_SENT', updated_at_utc=?, channel=? WHERE warning_id=?",
                (now, channel or item.get("channel") or "INSTITUTIONAL_HANDOFF", warning_id),
            )
            connection.commit()
        item = self.get_public_warning(warning_id) or item
        self.log_notification_event("BROADCAST_BLOCKED_NO_PROVIDER", {"warning_id": warning_id, "actor": actor, "provider_status": "NOT_CONFIGURED"}, warning_id=warning_id, incident_id=item.get("incident_id"), alert_id=item.get("alert_id"), actor=actor)
        return {"error": "provider_not_configured", "item": item}
