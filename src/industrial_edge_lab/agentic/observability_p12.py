"""P12: controlled local traces of a real P06 LangGraph workflow.

Cloud mode is EXPLICIT and restricted to synthetic data.
This demonstration accesses neither the OPC UA PLC nor the OT network.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import time
from datetime import datetime, timezone
from pathlib import Path

from industrial_edge_lab.agentic.workflow import compile_graph

TRACE_MODES = ("local", "langsmith")


def synthetic_incident() -> dict:
    """Provide the fixed public incident, the only accepted scenario."""
    return {
        "incident_id": "INC-P12-SYNTH-001",
        "machine_id": "MOTOR-001",
        "events": [{"machine_id": "MOTOR-001", "temperature_c": 93.0, "vibration_mm_s": 2.1}],
        "approved": False,
    }


def allow_langsmith(mode: str, environment: dict | None = None) -> None:
    """Reject cloud access without explicit opt-in and a LangSmith API key."""
    if mode not in TRACE_MODES:
        raise ValueError("Unknown tracing mode")
    settings = os.environ if environment is None else environment
    if mode == "langsmith":
        if settings.get("P12_ALLOW_LANGSMITH") != "YES":
            raise ValueError("Explicitly set P12_ALLOW_LANGSMITH=YES")
        if not settings.get("LANGSMITH_API_KEY", "").strip():
            raise ValueError("LANGSMITH_API_KEY missing")


def _safe_node(name: str) -> str:
    """Prevent unexpected node names from entering the trace report."""
    if not re.fullmatch(r"[a-z][a-z0-9_]{0,48}", name):
        raise ValueError("Invalid node name")
    return name


def trace_demo(mode: str = "local", output: Path | None = None) -> dict:
    """Execute real LangGraph nodes and log metadata only."""
    allow_langsmith(mode)
    if mode == "local":
        # A pre-existing environment variable cannot enable cloud tracing.
        os.environ["LANGSMITH_TRACING"] = "false"
    else:
        # Only explicitly requested LangSmith mode allows SDK telemetry.
        os.environ["LANGSMITH_TRACING"] = "true"
        os.environ.setdefault("LANGSMITH_PROJECT", "edge-ai-lab-p12-synthetic")
    graph = compile_graph()
    if graph is None:
        raise RuntimeError("LangGraph required: P06 graph unavailable")

    from langsmith import tracing_context

    incident = synthetic_incident()
    steps = []
    start = time.perf_counter()
    # 'updates' returns the actual results of the P06 graph nodes.
    # Never archive inputs or raw evidence in the local trace report.
    with tracing_context(enabled=(mode == "langsmith")):
        for update in graph.stream(incident, stream_mode="updates"):
            for name in update:
                steps.append(
                    {
                        "node": _safe_node(name),
                        "elapsed_ms": round((time.perf_counter() - start) * 1000, 2),
                    }
                )
    report = {
        "schema": "p12-observability-v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "incident_id": incident["incident_id"],
        "source": "synthetic-only",
        "mode": mode,
        "nodes": steps,
        "elapsed_total_ms": round((time.perf_counter() - start) * 1000, 2),
        "cloud_trace_requested": mode == "langsmith",
        "cloud_delivery_confirmed": False,
        "note": "Asynchronous transmission does not prove receipt by LangSmith.",
        "no_ot_actuation": True,
    }
    if output is not None:
        output = Path(output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> int:
    """CLI command with default output confined to untracked logs/."""
    parser = argparse.ArgumentParser(description="P12: LangGraph observability")
    parser.add_argument("--mode", choices=TRACE_MODES, default="local")
    parser.add_argument("--output", default="logs/p12-observability/latest.json")
    args = parser.parse_args()
    result = trace_demo(args.mode, Path(args.output))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
