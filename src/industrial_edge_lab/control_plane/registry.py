"""Durable SQLite registry for the simulated Edge fleet.

CLI: python -m industrial_edge_lab.control_plane.registry --db data/fleet.sqlite
Dependencies: Python standard library. IN: identifiers, versions and JSON heartbeats.
OUT: inventory, desired and actual state, audit log and freshness status.
P03 reconciliation simulates configuration changes, never an OTA update.
"""

from __future__ import annotations

import json
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

IDENTIFIER = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{2,63}$")
VERSION = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
SCHEMA = """
CREATE TABLE IF NOT EXISTS nodes (
 node_id TEXT PRIMARY KEY,
 desired_version TEXT NOT NULL DEFAULT 'v0.3.0',
 actual_version TEXT NOT NULL DEFAULT 'v0.2.0',
 platform TEXT NOT NULL DEFAULT 'linux-amd64-simulated',
 heartbeat_at TEXT,
 last_sequence INTEGER NOT NULL DEFAULT 0,
 created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS audit (
 id INTEGER PRIMARY KEY AUTOINCREMENT, node_id TEXT NOT NULL,
 event_type TEXT NOT NULL, detail TEXT NOT NULL, created_at TEXT NOT NULL
);
"""


def utc_now() -> str:
    """Return an ISO 8601 UTC timestamp with explicit timezone."""
    return datetime.now(timezone.utc).isoformat()


def validate_node(node_id: str) -> str:
    """Validate a stable node identifier supplied by the agent."""
    if not isinstance(node_id, str) or not IDENTIFIER.fullmatch(node_id):
        raise ValueError("Invalid node_id (3 to 64 alphanumeric characters/_/-)")
    return node_id


def validate_version(version: str) -> str:
    """Reject unreadable or excessively long version strings."""
    if not isinstance(version, str) or not VERSION.fullmatch(version):
        raise ValueError("Invalid version")
    return version


def connect(path: str | Path) -> sqlite3.Connection:
    """Initialize local storage with WAL for concurrent reads."""
    location = Path(path)
    location.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(location, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA busy_timeout=10000")
    db.executescript(SCHEMA)
    return db


def register(db: sqlite3.Connection, node_id: str, platform: str = "linux-amd64-simulated") -> dict:
    """Register a node idempotently without resetting its desired state."""
    validate_node(node_id)
    if not isinstance(platform, str) or len(platform) > 80 or not platform:
        raise ValueError("Invalid platform")
    with db:
        db.execute(
            "INSERT OR IGNORE INTO nodes(node_id,platform,created_at) VALUES(?,?,?)",
            (node_id, platform, utc_now()),
        )
    return get_node(db, node_id)


def get_node(db: sqlite3.Connection, node_id: str, ttl_seconds: int = 15) -> dict:
    """Return node state and calculate heartbeat freshness."""
    validate_node(node_id)
    row = db.execute("SELECT * FROM nodes WHERE node_id=?", (node_id,)).fetchone()
    if row is None:
        raise KeyError(node_id)
    result = dict(row)
    last = result["heartbeat_at"]
    result["online"] = (
        bool(last)
        and (datetime.now(timezone.utc) - datetime.fromisoformat(last)).total_seconds()
        <= ttl_seconds
    )
    result["converged"] = result["desired_version"] == result["actual_version"]
    return result


def list_nodes(db: sqlite3.Connection) -> list[dict]:
    """List registered nodes and their derived indicators."""
    return [
        get_node(db, row[0]) for row in db.execute("SELECT node_id FROM nodes ORDER BY node_id")
    ]


def set_desired(db: sqlite3.Connection, node_id: str, version: str) -> dict:
    """Declare a target version without changing the running version."""
    validate_version(version)
    get_node(db, node_id)
    with db:
        db.execute("UPDATE nodes SET desired_version=? WHERE node_id=?", (version, node_id))
        db.execute(
            "INSERT INTO audit(node_id,event_type,detail,created_at) VALUES(?,?,?,?)",
            (node_id, "desired_updated", json.dumps({"version": version}), utc_now()),
        )
    return get_node(db, node_id)


def heartbeat(db: sqlite3.Connection, node_id: str, actual_version: str, sequence: int) -> dict:
    """Update observed state and prevent sequence numbers from decreasing."""
    validate_version(actual_version)
    if type(sequence) is not int or sequence < 0:
        raise ValueError("sequence must be a non-negative integer")
    get_node(db, node_id)
    with db:
        result = db.execute(
            "UPDATE nodes SET actual_version=?, last_sequence=?, heartbeat_at=? "
            "WHERE node_id=? AND last_sequence<=?",
            (actual_version, sequence, utc_now(), node_id, sequence),
        )
    if result.rowcount != 1:
        raise ValueError("Stale heartbeat: sequence number is lower than the last one")
    return get_node(db, node_id)


def audit_events(db: sqlite3.Connection, limit: int = 30) -> list[dict]:
    """Display recent decisions without exposing secrets."""
    if not 1 <= limit <= 100:
        raise ValueError("limit out of range")
    return [
        dict(row) for row in db.execute("SELECT * FROM audit ORDER BY id DESC LIMIT ?", (limit,))
    ]


def main() -> None:
    """Display the inventory through the CLI without starting an HTTP server."""
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="data/fleet.sqlite")
    args = parser.parse_args()
    with connect(args.db) as db:
        print(json.dumps(list_nodes(db), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
