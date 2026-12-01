"""P07 outbox: JSON incident input, durable SQLite storage and acknowledgements.

CLI: python -m industrial_edge_lab.sync.outbox seed PATH NODE_ID PREFIX
Dependencies: sqlite3 and the standard library; independent of Docker.
Idempotency is based on event_id.
"""

from __future__ import annotations

import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path


def connect(path: str | Path) -> sqlite3.Connection:
    """Enable WAL and lock timeouts for concurrent agents."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(target, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA busy_timeout=10000")
    db.execute("""CREATE TABLE IF NOT EXISTS outbox (
        event_id TEXT PRIMARY KEY, node_id TEXT NOT NULL,
        payload TEXT NOT NULL, acked INTEGER NOT NULL DEFAULT 0,
        attempts INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL)""")
    return db


def validate(event_id: str, node_id: str, payload: dict) -> None:
    """Check message size and allowed identifier characters."""
    for key in (event_id, node_id):
        if not isinstance(key, str) or not 3 <= len(key) <= 80:
            raise ValueError("Invalid identifier")
        if not all(x.isalnum() or x in "-_.:" for x in key):
            raise ValueError("Forbidden character in identifier")
    if not isinstance(payload, dict) or not payload or len(json.dumps(payload)) > 8192:
        raise ValueError("Missing or oversized payload")


def enqueue(db: sqlite3.Connection, event_id: str, node_id: str, payload: dict) -> bool:
    """Write the task transactionally without deleting an existing event."""
    validate(event_id, node_id, payload)
    with db:
        result = db.execute(
            "INSERT OR IGNORE INTO outbox(event_id,node_id,payload,created_at) VALUES(?,?,?,?)",
            (
                event_id,
                node_id,
                json.dumps(payload, sort_keys=True),
                datetime.now(timezone.utc).isoformat(),
            ),
        )
    return result.rowcount == 1


def pending(db: sqlite3.Connection, limit: int = 50) -> list[dict]:
    """Return pending messages in stable creation order."""
    if not 1 <= limit <= 500:
        raise ValueError("Invalid limit")
    return [
        {**dict(row), "payload": json.loads(row["payload"])}
        for row in db.execute(
            "SELECT * FROM outbox WHERE acked=0 ORDER BY created_at,event_id LIMIT ?", (limit,)
        )
    ]


def attempted(db: sqlite3.Connection, event_id: str) -> None:
    """Count the attempt even when the network is unavailable."""
    with db:
        db.execute("UPDATE outbox SET attempts=attempts+1 WHERE event_id=?", (event_id,))


def acknowledge(db: sqlite3.Connection, event_id: str) -> None:
    """Mark the event sent only after explicit central confirmation."""
    with db:
        db.execute("UPDATE outbox SET acked=1 WHERE event_id=?", (event_id,))


def stats(db: sqlite3.Connection) -> dict:
    """Count messages without losing already acknowledged events."""
    row = db.execute(
        "SELECT COUNT(*) total, SUM(acked) acked, SUM(attempts) attempts FROM outbox"
    ).fetchone()
    return {
        "total": row["total"],
        "acked": row["acked"] or 0,
        "pending": row["total"] - (row["acked"] or 0),
        "attempts": row["attempts"] or 0,
    }


def main(argv: list[str]) -> int:
    """Seed unique test events without overwriting the existing database."""
    if len(argv) != 5 or argv[1] != "seed":
        print("Usage: seed PATH NODE_ID PREFIX")
        return 2
    with connect(argv[2]) as db:
        for seq in range(1, 6):
            enqueue(
                db,
                f"{argv[4]}-{seq:03d}",
                argv[3],
                {"incident_id": f"INC-{argv[4]}-{seq:03d}", "severity": "warning"},
            )
        print(json.dumps(stats(db)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
