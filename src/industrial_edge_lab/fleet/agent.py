"""Simulated Edge reconciliation agent using local outbound HTTPS/HTTP.

CLI: python -m industrial_edge_lab.fleet.agent
Dependencies: urllib and json from the standard library.
IN: FLEET_URL, EDGE_NODE_ID, AGENT_STATE_FILE.
OUT: control plane heartbeats, durable JSON state and stdout logs.
P04 verifies and installs JSON manifests only; no binary is executed.
"""

from __future__ import annotations

import json
import logging
import os
import signal
import threading
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request

from industrial_edge_lab.common.http import open_http
from industrial_edge_lab.fleet.ota import install_release

LOGGER = logging.getLogger("edge_lab.fleet_agent")


def request_json(base: str, route: str, method: str = "GET", payload: dict | None = None) -> dict:
    """Exchange JSON with the central API using a network timeout."""
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    request = Request(base.rstrip("/") + route, data=data, method=method)
    if data is not None:
        request.add_header("Content-Type", "application/json")
    with open_http(request, timeout=3) as response:
        return json.load(response)


def load_state(path: Path) -> dict:
    """Load durable local state or initialize a symbolic version."""
    if not path.exists():
        return {"actual_version": "v0.2.0", "sequence": 0}
    state = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(state.get("sequence"), int) or not isinstance(
        state.get("actual_version"), str
    ):
        raise ValueError("Invalid local state")
    return state


def save_state(path: Path, state: dict) -> None:
    """Save state atomically to withstand restarts."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(state, indent=2), encoding="utf-8")
    temporary.replace(path)


def reconcile_step(
    base: str, node_id: str, state: dict, auto_apply: bool = True, transport=request_json
) -> dict:
    """Run one cycle: registration, heartbeat, comparison and simulation.

    Args:
        base: Network URL of the control plane.
        node_id: Stable identifier of the simulated Edge device.
        state: Mutable node state with sequence and actual_version.
        auto_apply: Enables SYMBOLIC reconciliation only.
        transport: Injectable HTTP client for tests and Spyder.
    Returns:
        Enriched state containing the latest reconciliation decision.
    """
    transport(base, "/nodes/register", "POST", {"node_id": node_id})
    state["sequence"] += 1
    remote = transport(
        base,
        f"/nodes/{node_id}/heartbeat",
        "POST",
        {"actual_version": state["actual_version"], "sequence": state["sequence"]},
    )
    desired = remote["desired_version"]
    if desired != state["actual_version"] and auto_apply:
        LOGGER.info(
            "SIMULATION reconciliation %s: %s -> %s", node_id, state["actual_version"], desired
        )
        state["actual_version"] = desired
        state["decision"] = "simulated_apply"
        state["sequence"] += 1
        transport(
            base,
            f"/nodes/{node_id}/heartbeat",
            "POST",
            {"actual_version": desired, "sequence": state["sequence"]},
        )
    else:
        state["decision"] = "already_converged" if desired == state["actual_version"] else "pending"
    return state


def main() -> None:
    """Run a simulated agent continuously without destructive host commands."""
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s"
    )
    base = os.getenv("FLEET_URL", "http://127.0.0.1:8003")
    node_id = os.getenv("EDGE_NODE_ID", "EDGE-001")
    path = Path(os.getenv("AGENT_STATE_FILE", "data/fleet-agent-state.json"))
    interval = max(1.0, float(os.getenv("FLEET_HEARTBEAT_SECONDS", "3")))
    state = load_state(path)
    artifact_path = path.with_name("active-release.json")
    stop = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda _sig, _frame: stop.set())
    LOGGER.info("Starting %s: %s, Control Plane=%s", node_id, path, base)
    while not stop.is_set():
        try:
            # P04 disables P03 symbolic application: only the verified release
            # can change the local version, and every result is reported to the server.
            reconcile_step(base, node_id, state, auto_apply=False)
            remote = request_json(base, f"/nodes/{node_id}")
            desired = remote["desired_version"]
            if desired != state["actual_version"] and desired != state.get("failed_version"):
                try:
                    release = request_json(base, f"/releases/{desired}")
                except HTTPError as exc:
                    if exc.code != 404:
                        raise
                    LOGGER.info("No P04 release for %s; nothing installed", desired)
                else:
                    outcome = install_release(release, artifact_path, state["actual_version"])
                    if outcome["status"] == "healthy":
                        state["actual_version"] = desired
                        state.pop("failed_version", None)
                        state["sequence"] += 1
                        request_json(
                            base,
                            f"/nodes/{node_id}/heartbeat",
                            "POST",
                            {"actual_version": desired, "sequence": state["sequence"]},
                        )
                    else:
                        state["failed_version"] = desired
                    request_json(
                        base,
                        "/deployments/report",
                        "POST",
                        {
                            "node_id": node_id,
                            "version": desired,
                            "status": outcome["status"],
                            "detail": outcome["reason"],
                        },
                    )
                    LOGGER.info("Simulated OTA %s: version=%s result=%s", node_id, desired, outcome)
            # Clear the failure lock when a different target is selected.
            if desired == state["actual_version"]:
                state.pop("failed_version", None)
            save_state(path, state)
            LOGGER.info(
                "heartbeat %s seq=%d actual=%s decision=%s",
                node_id,
                state["sequence"],
                state["actual_version"],
                state["decision"],
            )
        except (HTTPError, URLError, OSError, ValueError, KeyError, json.JSONDecodeError) as exc:
            LOGGER.warning("Control plane unavailable or invalid state: %s", exc)
        stop.wait(interval)
    LOGGER.info("Agent %s stopped without closing the parent terminal", node_id)


if __name__ == "__main__":
    main()
