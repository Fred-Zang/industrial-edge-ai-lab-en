"""Local SQLite persistence for an Edge node that can operate offline.

IN: classified event dict (schema_version, machine_id, sequence, status).
OUT: inserted event or ignored duplicate; queryable counters and history.
CLI: python -m industrial_edge_lab.edge.store --db data/p02-demo.sqlite --stats
Dependencies: sqlite3, json and pathlib (standard library).
SQLite is self-contained and persists in the Edge /app/data volume.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    edge_node_id TEXT NOT NULL,
    machine_id TEXT NOT NULL,
    sequence INTEGER NOT NULL CHECK (sequence >= 0),
    run_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('NORMAL','ALERT')),
    anomaly INTEGER NOT NULL,
    payload TEXT NOT NULL,
    received_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
    UNIQUE(edge_node_id, machine_id, run_id, sequence)
);
CREATE INDEX IF NOT EXISTS idx_events_status ON events(status, id);
"""


def open_store(db_path: str | Path) -> sqlite3.Connection:
    """Open the database, create the schema and configure WAL concurrency.

    Args:
        db_path: Path to the SQLite file on disk.
    Returns:
        SQLite connection to be closed by the caller.
    """
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(str(path), timeout=10)
    try:
        connection.execute("PRAGMA busy_timeout=10000")
        schema = connection.execute(
            "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'events'"
        ).fetchone()
        # Never rewrite or silently reuse a database with the historical French constraint.
        if schema and "'ALERTE'" in (schema[0] or "").upper():
            raise sqlite3.OperationalError(
                "Legacy event schema: select a new database path; existing data is preserved."
            )
        connection.execute("PRAGMA journal_mode=WAL")
        connection.executescript(SCHEMA)
    except sqlite3.Error:
        connection.close()
        raise
    return connection


def insert_event(connection: sqlite3.Connection, event: dict) -> bool:
    """Store a measurement atomically; return False for a duplicate (QoS 1).

    Args:
        connection: Initialized SQLite database connection.
        event: Event enriched by the Edge classifier.
    Returns:
        True for a new event, False for a duplicate.
    Raises:
        KeyError, ValueError, sqlite3.Error: Invalid event or I/O failure.
    """
    node = event["edge_node_id"]
    machine = event["machine_id"]
    sequence = event["sequence"]
    status = event["status"]
    run_id = event.get("run_id", "legacy-p01")
    if not isinstance(node, str) or not node or not isinstance(machine, str) or not machine:
        raise ValueError("Invalid Edge or machine ID")
    if not isinstance(run_id, str) or not run_id:
        raise ValueError("Invalid run_id")
    if type(sequence) is not int or sequence < 0 or status not in ("NORMAL", "ALERT"):
        raise ValueError("Invalid sequence or status")
    body = json.dumps(event, ensure_ascii=False, allow_nan=False)
    with connection:
        cursor = connection.execute(
            """INSERT OR IGNORE INTO events
               (edge_node_id, machine_id, run_id, sequence, status, anomaly, payload)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (node, machine, run_id, sequence, status, int(bool(event.get("anomaly"))), body),
        )
    return cursor.rowcount == 1


def counts(connection: sqlite3.Connection) -> dict:
    """Return counts of persisted measurements and anomalies."""
    total, alerts = connection.execute(
        "SELECT COUNT(*), COALESCE(SUM(anomaly), 0) FROM events"
    ).fetchone()
    return {"total": int(total), "alerts": int(alerts)}


def last_events(connection: sqlite3.Connection, limit: int = 10) -> list[dict]:
    """Load the latest events, ordered from newest to oldest."""
    if not 1 <= limit <= 100:
        raise ValueError("limit must be between 1 and 100")
    rows = connection.execute(
        "SELECT payload FROM events ORDER BY id DESC LIMIT ?", (limit,)
    ).fetchall()
    return [json.loads(row[0]) for row in rows]


def main() -> None:
    """Print database statistics for node diagnostics."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="data/p02-demo.sqlite")
    parser.add_argument("--stats", action="store_true")
    args = parser.parse_args()
    connection = open_store(args.db)
    try:
        print(json.dumps(counts(connection), ensure_ascii=False))
    finally:
        connection.close()


if __name__ == "__main__":
    main()
