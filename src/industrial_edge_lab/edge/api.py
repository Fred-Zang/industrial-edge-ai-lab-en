"""Read-only query API for the Edge node.

IN: SQLite database /app/data/edge-events.sqlite populated through MQTT.
OUT: GET /health, GET /stats, GET /events?limit=10 (HTTP JSON).
CLI: python -m uvicorn industrial_edge_lab.edge.api:app --host 0.0.0.0 --port 8000
Dependencies: fastapi, uvicorn and edge.store.
Endpoints do not control PLCs or modify measurements.
"""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query

from industrial_edge_lab.edge.store import counts, last_events, open_store

app = FastAPI(title="Industrial Edge AI Lab — Node API", version="0.2.0")


def database_path() -> Path:
    """Resolve the SQLite file, configurable for tests and Docker."""
    return Path(os.getenv("EDGE_DB_FILE", "data/edge-events-en.sqlite"))


@app.get("/health")
def health() -> dict:
    """Check local SQLite access: 200 if available, otherwise 503."""
    try:
        conn = open_store(database_path())
        try:
            conn.execute("SELECT 1").fetchone()
        finally:
            conn.close()
        return {"status": "ok", "storage": "sqlite"}
    except (OSError, sqlite3.Error) as exc:
        raise HTTPException(status_code=503, detail="Storage unavailable") from exc


@app.get("/stats")
def stats() -> dict:
    """Expose local counters even without an MQTT broker connection."""
    conn = open_store(database_path())
    try:
        return counts(conn)
    finally:
        conn.close()


@app.get("/events")
def events(limit: int = Query(default=10, ge=1, le=100)) -> list[dict]:
    """Return the latest locally stored events."""
    conn = open_store(database_path())
    try:
        return last_events(conn, limit)
    finally:
        conn.close()
