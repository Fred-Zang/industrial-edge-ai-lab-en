"""P04 simulated release management, canary waves and deployment states.

CLI: imported by the FastAPI API; no remote binary execution.
Dependencies: sqlite3, hashlib and json from the standard library.
IN: versions, nodes and health reports. OUT: immutable manifests, rollout states and SQLite audit logs.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime, timezone

from industrial_edge_lab.control_plane.registry import get_node, set_desired, validate_version

SCHEMA = """
CREATE TABLE IF NOT EXISTS releases (
 version TEXT PRIMARY KEY, payload TEXT NOT NULL, sha256 TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS rollouts (
 rollout_id INTEGER PRIMARY KEY AUTOINCREMENT, version TEXT NOT NULL,
 phase TEXT NOT NULL, status TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS rollout_nodes (
 rollout_id INTEGER NOT NULL, node_id TEXT NOT NULL, wave INTEGER NOT NULL,
 status TEXT NOT NULL DEFAULT 'pending', detail TEXT NOT NULL DEFAULT '',
 PRIMARY KEY (rollout_id, node_id)
);
"""


def initialize(db: sqlite3.Connection) -> None:
    """Create P04 tables in an existing P03 registry without deleting data."""
    db.executescript(SCHEMA)


def timestamp() -> str:
    """Return an ISO UTC timestamp for release creation records."""
    return datetime.now(timezone.utc).isoformat()


def canonical(value: dict) -> str:
    """Serialize data in a stable order for SHA-256 digests."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def publish(db: sqlite3.Connection, version: str, healthy: bool = True) -> dict:
    """Publish an immutable release containing simulated JSON data only."""
    validate_version(version)
    if type(healthy) is not bool:
        raise ValueError("healthy must be a boolean")
    initialize(db)
    payload = canonical(
        {
            "application": "industrial-edge-runtime",
            "version": version,
            "healthcheck_pass": healthy,
            "schema_version": 1,
        }
    )
    sha = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    with db:
        db.execute(
            "INSERT OR IGNORE INTO releases VALUES(?,?,?,?)", (version, payload, sha, timestamp())
        )
    result = get_release(db, version)
    if result["sha256"] != sha:
        raise ValueError("Release already published with different content (immutability)")
    return result


def get_release(db: sqlite3.Connection, version: str) -> dict:
    """Return a verifiable manifest and JSON artifact."""
    validate_version(version)
    initialize(db)
    row = db.execute(
        "SELECT version,payload,sha256,created_at FROM releases WHERE version=?", (version,)
    ).fetchone()
    if row is None:
        raise KeyError(version)
    return dict(row)


def start_rollout(db: sqlite3.Connection, version: str, node_ids: list[str]) -> dict:
    """Schedule a canary on the first node and a second wave on the others."""
    get_release(db, version)
    if not 1 <= len(node_ids) <= 20 or len(set(node_ids)) != len(node_ids):
        raise ValueError("1 to 20 distinct nodes required")
    for node_id in node_ids:
        get_node(db, node_id)
    with db:
        cursor = db.execute(
            "INSERT INTO rollouts(version,phase,status,created_at) VALUES(?,'canary','running',?)",
            (version, timestamp()),
        )
        rollout_id = cursor.lastrowid
        if rollout_id is None:
            raise RuntimeError("Rollout identifier unavailable")
        for i, node_id in enumerate(node_ids):
            db.execute(
                "INSERT INTO rollout_nodes(rollout_id,node_id,wave) VALUES(?,?,?)",
                (rollout_id, node_id, 0 if i == 0 else 1),
            )
    set_desired(db, node_ids[0], version)
    return get_rollout(db, rollout_id)


def get_rollout(db: sqlite3.Connection, rollout_id: int) -> dict:
    """Expose each node's results and the active deployment stage."""
    initialize(db)
    row = db.execute("SELECT * FROM rollouts WHERE rollout_id=?", (rollout_id,)).fetchone()
    if row is None:
        raise KeyError(str(rollout_id))
    result = dict(row)
    result["nodes"] = [
        dict(item)
        for item in db.execute(
            "SELECT node_id,wave,status,detail FROM rollout_nodes WHERE rollout_id=? ORDER BY wave,node_id",
            (rollout_id,),
        )
    ]
    return result


def report(
    db: sqlite3.Connection, node_id: str, version: str, status: str, detail: str = ""
) -> list[dict]:
    """Store installation results; a failure stops the relevant rollout."""
    validate_version(version)
    if status not in {"healthy", "rolled_back"} or len(detail) > 500:
        raise ValueError("Invalid report")
    initialize(db)
    rows = db.execute(
        "SELECT rn.rollout_id FROM rollout_nodes rn JOIN rollouts r USING(rollout_id) "
        "WHERE rn.node_id=? AND r.version=? AND r.status='running' AND rn.status='pending'",
        (node_id, version),
    ).fetchall()
    for row in rows:
        rollout_id = row[0]
        with db:
            db.execute(
                "UPDATE rollout_nodes SET status=?,detail=? WHERE rollout_id=? AND node_id=?",
                (status, detail, rollout_id, node_id),
            )
            if status == "rolled_back":
                db.execute(
                    "UPDATE rollouts SET status='failed',phase='stopped' WHERE rollout_id=?",
                    (rollout_id,),
                )
    return [get_rollout(db, row[0]) for row in rows]


def advance(db: sqlite3.Connection, rollout_id: int) -> dict:
    """Open the next wave only after the canary is reported healthy."""
    rollout = get_rollout(db, rollout_id)
    if rollout["status"] != "running" or rollout["phase"] != "canary":
        raise ValueError("Rollout is not eligible to advance")
    first = [node for node in rollout["nodes"] if node["wave"] == 0]
    if len(first) != 1 or first[0]["status"] != "healthy":
        raise ValueError("Canary not validated: advancing to the next wave is forbidden")
    with db:
        db.execute("UPDATE rollouts SET phase='general' WHERE rollout_id=?", (rollout_id,))
    for node in rollout["nodes"]:
        if node["wave"] == 1:
            set_desired(db, node["node_id"], rollout["version"])
    return get_rollout(db, rollout_id)


def finish(db: sqlite3.Connection, rollout_id: int) -> dict:
    """Finish the rollout only when every node is healthy."""
    rollout = get_rollout(db, rollout_id)
    if rollout["status"] != "running" or any(n["status"] != "healthy" for n in rollout["nodes"]):
        raise ValueError("All nodes must be healthy before completion")
    with db:
        db.execute(
            "UPDATE rollouts SET status='completed',phase='done' WHERE rollout_id=?", (rollout_id,)
        )
    return get_rollout(db, rollout_id)
