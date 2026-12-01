"""Manage Docker Compose without modifying the historical project."""

import argparse
import json
import os
import subprocess
import time
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
PROJECT = "industrial-edge-ai-lab-en"
DIRECTORIES = (
    "docker-edge",
    "fleet-control",
    "fleet-edge-1",
    "fleet-edge-2",
    "fleet-edge-3",
    "sync-edge",
    "logs/docker-edge",
    "logs/docker-simulator",
)


def environment(runtime: Path) -> dict[str, str]:
    """Prepare volumes with the current Linux user permissions."""
    for directory in DIRECTORIES:
        (runtime / directory).mkdir(parents=True, exist_ok=True)
    return {
        **os.environ,
        "LAB_RUNTIME_DIR": str(runtime.resolve()),
        "LOCAL_UID": str(os.getuid()),
        "LOCAL_GID": str(os.getgid()),
    }


def command(project: str, *args: str) -> list[str]:
    return ["docker", "compose", "-f", str(ROOT / "compose.yaml"), "-p", project, *args]


def fetch(port: int, endpoint: str):
    with urlopen(f"http://127.0.0.1:{port}{endpoint}", timeout=5) as response:
        return json.load(response)


def wait_for_data(source: str | None = None, timeout: float = 120) -> dict:
    """Wait for received events, an anomaly and three registered agents."""
    deadline = time.monotonic() + timeout
    last = "services are starting"
    while time.monotonic() < deadline:
        try:
            events = fetch(8002, "/events?limit=100")
            nodes = fetch(8003, "/nodes")
            dashboard = fetch(8008, "/api/snapshot")
            matching = [e for e in events if source is None or e.get("source") == source]
            ids = {e["machine_id"] for e in matching}
            if (
                {"MOTOR-001", "MOTOR-002", "PUMP-003"} <= ids
                and any(e["status"] == "ALERT" for e in matching)
                and any(
                    e.get("ml_inference", {}).get("model_version")
                    not in (None, "fallback-rules-p01")
                    for e in matching
                )
                and len(nodes) == 3
                and dashboard["status"] == "ok"
                and dashboard["actions_enabled"] is False
            ):
                return {
                    "source": source,
                    "events": len(matching),
                    "machines": sorted(ids),
                    "fleet_nodes": len(nodes),
                    "dashboard": dashboard["status"],
                    "actions_enabled": False,
                    "sample": matching[0],
                }
            last = f"events={len(matching)} machines={ids} nodes={len(nodes)} dashboard={dashboard['status']}"
        except (OSError, ValueError, KeyError) as exc:
            last = str(exc)
        time.sleep(2)
    raise RuntimeError(f"Expected data unavailable: {last}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["up", "down", "status", "demo"])
    parser.add_argument("--profile", choices=["mqtt", "opcua"], default="mqtt")
    args = parser.parse_args()
    env = environment(ROOT / "data/runtime-en")
    if args.action == "demo":
        print(json.dumps(wait_for_data(), indent=2, ensure_ascii=False))
        return 0
    if args.action == "up":
        # Prevent both producers from feeding the same Edge service at once.
        other = ["opcua-plc", "opcua-gateway"] if args.profile == "mqtt" else ["simulator"]
        subprocess.run(
            command(PROJECT, "--profile", "*", "stop", *other), env=env, cwd=ROOT, check=True
        )
        # Build once before starting services that share the image.
        subprocess.run(
            command(PROJECT, "--profile", args.profile, "build", "edge"),
            env=env,
            cwd=ROOT,
            check=True,
        )
        params = ["--profile", args.profile, "up", "-d", "--no-build"]
    else:
        params = ["--profile", "*", "down" if args.action == "down" else "ps"]
    return subprocess.run(command(PROJECT, *params), env=env, cwd=ROOT).returncode


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, subprocess.CalledProcessError) as exc:
        print(f"[ERROR] {exc}")
        raise SystemExit(1)
