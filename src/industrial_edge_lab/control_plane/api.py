"""Local HTTP API for the P03 control plane.

CLI: uvicorn industrial_edge_lab.control_plane.api:app --host 127.0.0.1 --port 8003
Dependencies: FastAPI, sqlite3. IN: REST JSON configuration and heartbeats.
OUT: JSON inventory, versions and audit events. No real deployment in P03.
IMPORTANT: no general authentication; host port is bound to 127.0.0.1 only.
"""

from __future__ import annotations

import hmac
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from industrial_edge_lab.control_plane.deployments import (
    advance,
    finish,
    get_release,
    get_rollout,
    publish,
    report,
    start_rollout,
)
from industrial_edge_lab.control_plane.registry import (
    audit_events,
    connect,
    get_node,
    heartbeat,
    list_nodes,
    register,
    set_desired,
)
from industrial_edge_lab.sync.inbox import ids as sync_ids
from industrial_edge_lab.sync.inbox import ingest as sync_ingest

app = FastAPI(title="Industrial Edge AI Lab — Fleet Control Plane", version="0.4.0")


class RegisterRequest(BaseModel):
    """Initial registration of simulated hardware."""

    node_id: str = Field(min_length=3, max_length=64)
    platform: str = Field(default="linux-amd64-simulated", max_length=80)


class HeartbeatRequest(BaseModel):
    """Observed state reported by an Edge agent."""

    actual_version: str = Field(min_length=1, max_length=64)
    sequence: int = Field(ge=0)


class DesiredRequest(BaseModel):
    """Declaration of desired state without executing a binary."""

    version: str = Field(min_length=1, max_length=64)


@contextmanager
def database():
    """Create a connection per request and always close it."""
    path = Path(os.getenv("FLEET_DB_FILE", "data/fleet.sqlite"))
    db = connect(path)
    try:
        yield db
    finally:
        db.close()


def safely(call):
    """Convert domain errors into explicit HTTP errors."""
    try:
        with database() as db:
            return call(db)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=f"Unknown node: {exc}") from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except sqlite3.Error as exc:
        raise HTTPException(status_code=503, detail="Registry temporarily unavailable") from exc


@app.get("/health")
def health_check():
    """Expose HTTP health and verify SQLite access."""
    safely(lambda db: db.execute("SELECT 1").fetchone())
    return {"status": "ok", "component": "control-plane"}


@app.get("/nodes")
def nodes():
    """List nodes and convergence toward their desired state."""
    return safely(list_nodes)


@app.get("/nodes/{node_id}")
def node(node_id: str):
    """Return the observed state of a simulated Edge device."""
    return safely(lambda db: get_node(db, node_id))


@app.post("/nodes/register")
def node_register(payload: RegisterRequest):
    """Register a simulated device idempotently."""
    return safely(lambda db: register(db, payload.node_id, payload.platform))


@app.post("/nodes/{node_id}/heartbeat")
def node_heartbeat(node_id: str, payload: HeartbeatRequest):
    """Accept a monotonic heartbeat and update the observed version."""
    return safely(lambda db: heartbeat(db, node_id, payload.actual_version, payload.sequence))


@app.put("/nodes/{node_id}/desired")
def node_desired(node_id: str, payload: DesiredRequest):
    """Change only the desired state, not actual industrial software."""
    return safely(lambda db: set_desired(db, node_id, payload.version))


@app.get("/audit")
def audit(limit: int = 30):
    """List configuration changes recorded through the API."""
    return safely(lambda db: audit_events(db, limit))


class ReleaseRequest(BaseModel):
    """Demo release: a JSON artifact, not an executable program."""

    version: str = Field(min_length=1, max_length=64)
    healthy: bool = True


class RolloutRequest(BaseModel):
    """Ordered nodes: first is the canary, the others form the second wave."""

    version: str = Field(min_length=1, max_length=64)
    node_ids: list[str] = Field(min_length=1, max_length=20)


class DeploymentReport(BaseModel):
    """Report from an agent after integrity and health checks."""

    node_id: str
    version: str
    status: str
    detail: str = ""


@app.post("/releases")
def api_release(payload: ReleaseRequest):
    """Publish an immutable demo release artifact (JSON only)."""
    return safely(lambda db: publish(db, payload.version, payload.healthy))


@app.get("/releases/{version}")
def api_get_release(version: str):
    """Expose versioned content with its SHA-256 checksum."""
    return safely(lambda db: get_release(db, version))


@app.post("/rollouts")
def api_start_rollout(payload: RolloutRequest):
    """Initially target only the canary; other nodes wait."""
    return safely(lambda db: start_rollout(db, payload.version, payload.node_ids))


@app.get("/rollouts/{rollout_id}")
def api_get_rollout(rollout_id: int):
    """Expose rollout stages and individual node statuses."""
    return safely(lambda db: get_rollout(db, rollout_id))


@app.post("/rollouts/{rollout_id}/advance")
def api_advance_rollout(rollout_id: int):
    """Allow the general wave after confirmed canary success."""
    return safely(lambda db: advance(db, rollout_id))


@app.post("/rollouts/{rollout_id}/finish")
def api_finish_rollout(rollout_id: int):
    """Mark completed only after confirmation from every node."""
    return safely(lambda db: finish(db, rollout_id))


@app.post("/deployments/report")
def api_deployment_report(payload: DeploymentReport):
    """Record healthy or rolled_back and stop a failed campaign."""
    return safely(
        lambda db: report(db, payload.node_id, payload.version, payload.status, payload.detail)
    )


# The fixed token is for the private lab network, not production.
class SyncRequest(BaseModel):
    """Bounded JSON event for the central inbox."""

    event_id: str = Field(min_length=3, max_length=80)
    node_id: str = Field(min_length=3, max_length=80)
    payload: dict


def verify_sync_token(token: str | None) -> None:
    """Reject calls without the demo token without logging its value."""
    expected = os.getenv("SYNC_SHARED_TOKEN", "demo-local-p07-only")
    if not token or not hmac.compare_digest(token, expected):
        raise HTTPException(status_code=401, detail="Unauthorized access")


@app.post("/sync/events")
def sync_events(payload: SyncRequest, x_lab_token: str | None = Header(default=None)):
    """Return a stable ACK, including on retries."""
    verify_sync_token(x_lab_token)
    return safely(lambda db: sync_ingest(db, payload.event_id, payload.node_id, payload.payload))


@app.get("/sync/events")
def sync_events_list(x_lab_token: str | None = Header(default=None)):
    """Expose received identifiers to verify recovery."""
    verify_sync_token(x_lab_token)
    return safely(sync_ids)
