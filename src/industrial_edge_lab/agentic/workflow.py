"""LangGraph: IN simulated incident, OUT evidence-based diagnosis and HITL audit.

CLI: python -m industrial_edge_lab.agentic.workflow
Dependencies: langgraph (recommended), optional sqlite3. No OT actuation.
A fallback executor traverses the same nodes deterministically.
"""

from __future__ import annotations

import json
import math
import sys
from copy import deepcopy
from typing import TypedDict, cast

from industrial_edge_lab.ml.model import predict_or_fallback


class IncidentState(TypedDict, total=False):
    """Inspectable and archivable graph data contract."""

    incident_id: str
    machine_id: str
    events: list[dict]
    model_result: dict
    hypotheses: list[str]
    evidence: list[dict]
    decision: str
    report: dict
    audit: list[str]
    approved: bool
    tool_error: str


def read_telemetry(state: IncidentState) -> dict:
    """Read-only tool: at most 10 events, without network access."""
    rows = state.get("events", [])
    if not isinstance(rows, list) or len(rows) > 10:
        raise ValueError("Missing events or event limit exceeded (10)")
    machine = state.get("machine_id", "")
    if not isinstance(machine, str) or len(machine) > 64 or not machine:
        raise ValueError("Invalid machine_id")
    valid = [
        dict(row) for row in rows if isinstance(row, dict) and row.get("machine_id") == machine
    ]
    if not valid:
        return {
            "evidence": [],
            "tool_error": "no valid telemetry",
            "audit": state.get("audit", []) + ["telemetry:empty"],
        }
    return {"evidence": valid, "audit": state.get("audit", []) + ["telemetry:read-only"]}


def classify(state: IncidentState) -> dict:
    """Analyze the latest measurement without making unsupported hypotheses."""
    evidence = state.get("evidence", [])
    if not evidence:
        return {
            "model_result": {},
            "hypotheses": ["Data unavailable"],
            "audit": state.get("audit", []) + ["classification:missing"],
        }
    # Measurements on opposite sides of a threshold in the same window
    # without a usable timeline require human review.
    try:
        signatures = set()
        for item in evidence:
            t, v = item["temperature_c"], item["vibration_mm_s"]
            if any(
                isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x)
                for x in (t, v)
            ):
                raise ValueError("Non-numeric or non-finite measurement")
            signatures.add((t > 80, v > 4))
        if len(signatures) > 1:
            return {
                "model_result": {},
                "hypotheses": ["Contradictory measurements require review"],
                "tool_error": "inconsistent measurements in the window",
                "audit": state.get("audit", []) + ["classification:contradictory"],
            }
    except (KeyError, TypeError, ValueError, OverflowError):
        return {
            "model_result": {},
            "hypotheses": ["Unusable measurement"],
            "tool_error": "invalid measurement",
            "audit": state.get("audit", []) + ["classification:invalid"],
        }
    row = evidence[-1]
    try:
        model = predict_or_fallback(
            "data/ml/model-p05.json", row["temperature_c"], row["vibration_mm_s"]
        )
    except (KeyError, TypeError, ValueError):
        return {
            "model_result": {},
            "hypotheses": ["Unusable measurement"],
            "audit": state.get("audit", []) + ["classification:invalid"],
        }
    hypotheses = []
    if row["temperature_c"] > 80:
        hypotheses.append("Temperature above the P01 reference threshold")
    if row["vibration_mm_s"] > 4:
        hypotheses.append("Vibration above the P01 reference threshold")
    if not hypotheses:
        hypotheses.append("No anomaly according to local rules")
    return {
        "model_result": model,
        "hypotheses": hypotheses,
        "audit": state.get("audit", []) + ["classification:deterministic"],
    }


def human_gate(state: IncidentState) -> dict:
    """Safety gate: only the report may be approved, never machine actuation."""
    outcome = "approved_report_only" if state.get("approved") else "human_review_required"
    if state.get("tool_error") or not state.get("model_result"):
        outcome = "insufficient_evidence"
    return {"decision": outcome, "audit": state.get("audit", []) + ["hitl:" + outcome]}


def render_report(state: IncidentState) -> dict:
    """Create a traceable diagnosis without inventing documentary sources."""
    report = {
        "incident_id": state.get("incident_id"),
        "machine_id": state.get("machine_id"),
        "hypotheses": state.get("hypotheses", []),
        "sources": [f"synthetic-event:{i}" for i, _ in enumerate(state.get("evidence", []))],
        "model": state.get("model_result", {}).get("model_version", "none"),
        "decision": state.get("decision"),
        "action_ot": "PROHIBITED",
    }
    return {"report": report, "audit": state.get("audit", []) + ["report:rendered"]}


def route_after_classify(state: IncidentState) -> str:
    """Insufficient evidence must never be approved."""
    return "insufficient" if state.get("tool_error") or not state.get("model_result") else "review"


def insufficient(state: IncidentState) -> dict:
    """Record abstention when the evidence is inconclusive."""
    return {
        "decision": "insufficient_evidence",
        "audit": state.get("audit", []) + ["hitl:insufficient_evidence"],
    }


def review_interrupt(state: IncidentState) -> dict:
    """Pause the graph before explicit report approval."""
    from langgraph.types import interrupt

    answer = interrupt(
        {"incident_id": state.get("incident_id"), "hypotheses": state.get("hypotheses", [])}
    )
    decision = "approved_report_only" if answer is True else "human_review_required"
    return {"decision": decision, "audit": state.get("audit", []) + ["hitl:" + decision]}


def compile_graph(interactive: bool = False, checkpointer=None):
    """Build a real LangGraph StateGraph when available."""
    try:
        from langgraph.graph import END, START, StateGraph
    except ImportError:
        return None
    graph = StateGraph(IncidentState)
    from industrial_edge_lab.agentic.tools import read_telemetry_node

    graph.add_node("read_telemetry", read_telemetry_node)
    graph.add_node("classify", classify)
    graph.add_node("human_gate", review_interrupt if interactive else human_gate)
    graph.add_node("insufficient", insufficient)
    graph.add_node("render_report", render_report)
    graph.add_edge(START, "read_telemetry")
    graph.add_edge("read_telemetry", "classify")
    graph.add_conditional_edges(
        "classify", route_after_classify, {"review": "human_gate", "insufficient": "insufficient"}
    )
    graph.add_edge("human_gate", "render_report")
    graph.add_edge("insufficient", "render_report")
    graph.add_edge("render_report", END)
    if interactive and checkpointer is None:
        from langgraph.checkpoint.memory import InMemorySaver

        checkpointer = InMemorySaver()
    return graph.compile(checkpointer=checkpointer)


def run(incident: IncidentState, use_langgraph: bool = True) -> IncidentState:
    """Execute the typed graph and retain an engine-independent audit trail."""
    # Never reuse decisions or evidence supplied by the caller.
    state: IncidentState = {
        "incident_id": incident.get("incident_id", ""),
        "machine_id": incident.get("machine_id", ""),
        "events": deepcopy(incident.get("events", [])),
        "approved": incident.get("approved") is True,
        "audit": [],
    }
    graph = compile_graph() if use_langgraph else None
    if use_langgraph and graph is None:
        raise RuntimeError("LangGraph unavailable: explicitly select deterministic mode")
    if graph is not None:
        from langsmith import tracing_context

        with tracing_context(enabled=False):
            return cast(IncidentState, graph.invoke(state))
    for node in (read_telemetry, classify):
        state.update(cast(IncidentState, node(state)))
    gate = insufficient if route_after_classify(state) == "insufficient" else human_gate
    for node in (gate, render_report):
        state.update(cast(IncidentState, node(state)))
    return state


def main() -> int:
    """Demonstrate the workflow without network or physical machine access."""
    incident: IncidentState = {
        "incident_id": "INC-P06-001",
        "machine_id": "MOTOR-001",
        "events": [{"machine_id": "MOTOR-001", "temperature_c": 93.0, "vibration_mm_s": 2.0}],
        "approved": False,
    }
    print(json.dumps(run(incident), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
