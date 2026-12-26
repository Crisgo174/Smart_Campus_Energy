"""Local edge-gateway storage for privacy-minimised campus telemetry."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any


class EdgeGateway:
    """Aggregate sensor state locally and persist snapshots without personal identifiers."""

    def __init__(self, database: str | Path = "data/edge_gateway.db"):
        self.database = Path(database)
        self.database.parent.mkdir(parents=True, exist_ok=True)
        self._initialise()

    def _connect(self):
        connection = sqlite3.connect(self.database, timeout=10)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialise(self) -> None:
        with self._connect() as connection:
            connection.execute("""CREATE TABLE IF NOT EXISTS telemetry (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                recorded_at TEXT NOT NULL,
                building TEXT NOT NULL,
                occupancy_count INTEGER NOT NULL,
                temperature_mean REAL,
                lighting_kw REAL NOT NULL,
                hvac_kw REAL NOT NULL,
                total_kw REAL NOT NULL,
                payload TEXT NOT NULL
            )""")

    def ingest(self, snapshot: dict[str, Any]) -> int:
        """Store a campus-level aggregate; no names, IDs or individual movement trails."""
        payload = json.dumps({"source": "simulated_edge_gateway", "schema_version": 1})
        with self._connect() as connection:
            cursor = connection.execute(
                """INSERT INTO telemetry (recorded_at, building, occupancy_count, temperature_mean,
                   lighting_kw, hvac_kw, total_kw, payload) VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (snapshot["recorded_at"], snapshot.get("building", "Campus demonstration"),
                 int(snapshot["occupancy_count"]), snapshot.get("temperature_mean"),
                 float(snapshot["lighting_kw"]), float(snapshot["hvac_kw"]),
                 float(snapshot["total_kw"]), payload),
            )
            return int(cursor.lastrowid)

    def recent(self, limit: int = 100) -> list[dict]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT * FROM telemetry ORDER BY id DESC LIMIT ?", (max(1, min(limit, 1000)),)
            ).fetchall()
        return [dict(row) for row in rows]

    def count(self) -> int:
        with self._connect() as connection:
            return int(connection.execute("SELECT COUNT(*) FROM telemetry").fetchone()[0])

    def delete_older_than(self, days: int = 30) -> int:
        """Remove telemetry older than the configured retention period."""
        from datetime import datetime, timedelta

        cutoff = (datetime.now() - timedelta(days=max(1, days))).isoformat(timespec="seconds")
        with self._connect() as connection:
            cursor = connection.execute("DELETE FROM telemetry WHERE recorded_at < ?", (cutoff,))
            return int(cursor.rowcount)

    def delete_all(self) -> None:
        with self._connect() as connection:
            connection.execute("DELETE FROM telemetry")
