"""Synthetic demonstration: Edge processing followed by supervised diagnosis."""

import argparse
import json
from pathlib import Path

from industrial_edge_lab.agentic.evaluation_p13 import local_evaluation
from industrial_edge_lab.agentic.session import DiagnosticSession
from industrial_edge_lab.edge.processing import classify_message


def demo() -> dict:
    """Run the components in memory, without a broker, cloud or PLC."""
    event = classify_message(
        {
            "schema_version": 1,
            "machine_id": "MOTOR-001",
            "sequence": 1,
            "temperature_c": 93.0,
            "vibration_mm_s": 2.0,
        }
    )
    if not event["anomaly"]:
        raise RuntimeError("The scenario must trigger an Edge anomaly")
    session = DiagnosticSession()
    initial = session.start(
        {"incident_id": "DEMO-R03", "machine_id": "MOTOR-001", "events": [event]}
    )
    if not initial.get("__interrupt__"):
        raise RuntimeError("Human review must pause the graph")
    print("Report paused: simulated human review (refusal by default).")
    result = session.resume(False)
    return {
        "edge_status": event["status"],
        "interrupted": True,
        "report": result["report"],
        "audit": result["audit"],
        "approval_mode": "simulated_refusal",
    }


def main() -> int:
    """Run the supervised demonstration or local benchmark according to the arguments."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--benchmark", action="store_true")
    args = parser.parse_args()
    result = (
        local_evaluation(Path("reports/R03/benchmark.json"), use_langgraph=True)
        if args.benchmark
        else demo()
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return int(args.benchmark and result["passed"] != result["total"])


if __name__ == "__main__":
    raise SystemExit(main())
