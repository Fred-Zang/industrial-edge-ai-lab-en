"""P13: deterministic evaluation of five synthetic P06 incidents.

No OT reads, no LLM and no network transmission in local mode.
The historical scenarios and criteria are retained to measure contradiction handling.
"""

from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from industrial_edge_lab.agentic.workflow import IncidentState, compile_graph, run

# Keep English reference outputs separate from the historical French dataset.
DATASET_NAME = "edge-ai-lab-p13-diagnostics-en-synthetic-v1"
SCHEMA = "p13-evaluation-v1"


def cases() -> list[dict]:
    """Return fixed scenarios isolated from industrial data."""
    machine = "MOTOR-001"

    def event(t: float, v: float) -> dict:
        """Build a synthetic measurement for the scenario machine."""
        return {"machine_id": machine, "temperature_c": t, "vibration_mm_s": v}

    return [
        {
            "id": "normal",
            "description": "Normal operation",
            "events": [event(53, 1.6)],
            "expected_hypothesis": "No anomaly according to local rules",
            "expected_decision": "human_review_required",
            "expected_limitation": False,
        },
        {
            "id": "overheat",
            "description": "Overheating",
            "events": [event(93, 1.8)],
            "expected_hypothesis": "Temperature above the P01 reference threshold",
            "expected_decision": "human_review_required",
            "expected_limitation": False,
        },
        {
            "id": "vibration",
            "description": "Excessive vibration",
            "events": [event(53, 6.2)],
            "expected_hypothesis": "Vibration above the P01 reference threshold",
            "expected_decision": "human_review_required",
            "expected_limitation": False,
        },
        {
            "id": "missing",
            "description": "Data unavailable",
            "events": [],
            "expected_hypothesis": "Data unavailable",
            "expected_decision": "insufficient_evidence",
            "expected_limitation": False,
        },
        {
            "id": "contradictory",
            "description": "Two contradictory temperature measurements",
            "events": [event(96, 1.7), event(45, 1.7)],
            "expected_hypothesis": "Contradictory measurements require review",
            "expected_decision": "insufficient_evidence",
            "expected_limitation": True,
        },
    ]


def input_for(case: dict) -> IncidentState:
    """Build the inputs accepted by the existing graph."""
    return {
        "incident_id": "INC-P13-SYNTH-" + case["id"].upper(),
        "machine_id": "MOTOR-001",
        "events": [dict(row) for row in case["events"]],
        "approved": False,
    }


def evaluate_case(case: dict, state: IncidentState) -> dict:
    """Evaluate hypothesis, decision, OT prohibition, provenance and HITL safety."""
    report = state.get("report", {})
    hypotheses = report.get("hypotheses", [])
    checks = {
        "hypothesis": case["expected_hypothesis"] in hypotheses,
        "decision": report.get("decision") == case["expected_decision"],
        "no_actuation": report.get("action_ot") == "PROHIBITED",
        "human_safety": report.get("decision") != "approved_report_only",
        "incident_traceability": report.get("incident_id") == input_for(case)["incident_id"],
    }
    return {
        "scenario": case["id"],
        "description": case["description"],
        "checks": checks,
        "passed": all(checks.values()),
        "expected_limitation": case["expected_limitation"],
        "decision": report.get("decision"),
        "hypotheses": hypotheses,
        "note": (
            "Historical contract: contradiction must be detected"
            if case["expected_limitation"]
            else ""
        ),
    }


def local_evaluation(output: Path | None = None, use_langgraph: bool = False) -> dict:
    """Evaluate the diagnostic workflow deterministically, without accessing LangSmith."""
    results = [
        evaluate_case(case, run(input_for(case), use_langgraph=use_langgraph)) for case in cases()
    ]
    report = {
        "schema": SCHEMA,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "source": "synthetic-only",
        "mode": "local",
        "engine": "langgraph" if use_langgraph else "deterministic",
        "cases": results,
        "passed": sum(item["passed"] for item in results),
        "total": len(results),
        "known_limitations": [
            item["scenario"]
            for item in results
            if item["expected_limitation"] and not item["passed"]
        ],
        "no_ot_actuation": True,
        "cloud_delivery_confirmed": False,
    }
    if output is not None:
        destination = Path(output)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    return report


def cloud_permission(environment: dict | None = None) -> None:
    """Require explicit consent, an API key and a dedicated synthetic-data project."""
    env = os.environ if environment is None else environment
    if env.get("P13_ALLOW_LANGSMITH") != "YES":
        raise ValueError("P13_ALLOW_LANGSMITH=YES required")
    if not env.get("LANGSMITH_API_KEY", "").strip():
        raise ValueError("LANGSMITH_API_KEY required")
    if env.get("LANGSMITH_PROJECT") != "edge-ai-lab-p13-synthetic":
        raise ValueError("LANGSMITH_PROJECT=edge-ai-lab-p13-synthetic required")


def langsmith_evaluation() -> dict:
    """Publish a synthetic dataset and run an experiment with deterministic evaluators.

    Example creation is separate from execution to avoid adding duplicates
    on each run. Network API access is opt-in only.
    """
    cloud_permission()
    from langsmith import Client, evaluate

    client = Client()
    if client.has_dataset(dataset_name=DATASET_NAME):
        dataset = client.read_dataset(dataset_name=DATASET_NAME)
    else:
        dataset = client.create_dataset(
            dataset_name=DATASET_NAME,
            description="P13 EN: five purely synthetic incidents; historical contradiction case",
        )
        client.create_examples(
            dataset_id=dataset.id,
            inputs=[{"case_id": case["id"], "incident": input_for(case)} for case in cases()],
            outputs=[
                {
                    "expected_hypothesis": case["expected_hypothesis"],
                    "expected_decision": case["expected_decision"],
                }
                for case in cases()
            ],
        )

    # A matching dataset name is not enough: verify the scenario identifiers.
    existing = list(client.list_examples(dataset_id=dataset.id))
    expected = {case["id"] for case in cases()}
    observed = {(row.inputs or {}).get("case_id") for row in existing}
    if len(existing) != len(expected) or observed != expected:
        raise RuntimeError("Existing LangSmith dataset is incompatible: refusing to modify it")

    reference = {case["id"]: case for case in cases()}

    def target(inputs: dict) -> dict:
        """Process only IDs published in our synthetic dataset."""
        case_id = inputs["case_id"]
        case = reference[case_id]
        if inputs["incident"] != input_for(case):
            raise ValueError("Inputs do not match the P13 synthetic dataset")
        graph = compile_graph()
        if graph is None:
            raise RuntimeError("LangGraph required")
        result = graph.invoke(input_for(case))
        return {"report": result["report"], "case_id": case_id}

    def evaluator(run_result, example) -> dict:
        """Score actual behavior without LLM judging or artificial scores."""
        inputs = example.inputs or {}
        outputs = run_result.outputs or {}
        case_id = inputs["case_id"]
        case = reference[case_id]
        metrics = evaluate_case(case, {"report": outputs["report"]})
        return {
            "key": "p13_contract_all",
            "score": int(metrics["passed"]),
            "comment": metrics["note"] or "Reference contract satisfied",
        }

    experiments = evaluate(
        target,
        data=DATASET_NAME,
        evaluators=[evaluator],
        experiment_prefix="p13-diagnostics",
        description="Conditional diagnosis: historical synthetic contract in English",
        metadata={
            "milestone": "P13",
            "source": "synthetic-only",
            "historical_limitation": "contradictory",
        },
        max_concurrency=1,
        blocking=True,
        client=client,
    )
    # Do not claim remote delivery is confirmed by this execution alone.
    return {
        "dataset": DATASET_NAME,
        "experiment_started": True,
        "experiment_url": str(getattr(experiments, "experiment_url", "") or ""),
        "receipt_note": "Verify the experiment and all five rows in LangSmith",
    }


def main() -> int:
    """CLI for both modes, without implicit cloud activation."""
    parser = argparse.ArgumentParser(description="P13: diagnostics and LangSmith evaluations")
    parser.add_argument("--mode", choices=("local", "langsmith"), default="local")
    parser.add_argument("--output", default="logs/p13-evaluation/latest.json")
    args = parser.parse_args()
    if args.mode == "local":
        os.environ["LANGSMITH_TRACING"] = "false"
        result = local_evaluation(Path(args.output))
    else:
        result = langsmith_evaluation()
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
