"""P13 contracts, including the historical limitation fix."""

import json

import pytest

from industrial_edge_lab.agentic.evaluation_p13 import (
    DATASET_NAME,
    cases,
    cloud_permission,
    evaluate_case,
    input_for,
    local_evaluation,
)
from industrial_edge_lab.agentic.workflow import run


def test_five_named_scenarios():
    assert [case["id"] for case in cases()] == [
        "normal",
        "overheat",
        "vibration",
        "missing",
        "contradictory",
    ]
    assert DATASET_NAME == "edge-ai-lab-p13-diagnostics-en-synthetic-v1"


@pytest.mark.parametrize("case", cases(), ids=lambda case: case["id"])
def test_all_scenarios_are_synthetic_and_never_approved(case):
    payload = input_for(case)
    assert payload["approved"] is False
    assert payload["incident_id"].startswith("INC-P13-SYNTH-")
    assert all(row["machine_id"] == "MOTOR-001" for row in payload["events"])


def test_five_cases_pass_and_contradiction_is_detected(tmp_path):
    result = local_evaluation(tmp_path / "eval.json")
    assert result["total"] == 5
    assert result["passed"] == 5
    assert result["known_limitations"] == []
    assert json.loads((tmp_path / "eval.json").read_text(encoding="utf-8"))["passed"] == 5
    assert result["no_ot_actuation"] is True


def test_contradiction_requires_abstention():
    case = cases()[-1]
    result = evaluate_case(case, run(input_for(case), use_langgraph=False))
    assert result["passed"] is True
    assert result["checks"]["no_actuation"] is True
    assert result["checks"]["hypothesis"] is True


def test_cloud_requires_double_opt_in_and_project():
    with pytest.raises(ValueError, match="P13_ALLOW_LANGSMITH"):
        cloud_permission({})
    with pytest.raises(ValueError, match="LANGSMITH_API_KEY"):
        cloud_permission({"P13_ALLOW_LANGSMITH": "YES"})
    with pytest.raises(ValueError, match="LANGSMITH_PROJECT"):
        cloud_permission({"P13_ALLOW_LANGSMITH": "YES", "LANGSMITH_API_KEY": "demo"})
    cloud_permission(
        {
            "P13_ALLOW_LANGSMITH": "YES",
            "LANGSMITH_API_KEY": "demo",
            "LANGSMITH_PROJECT": "edge-ai-lab-p13-synthetic",
        }
    )


def test_english_diagnostic_output():
    expected = [
        "No anomaly according to local rules",
        "Temperature above the P01 reference threshold",
        "Vibration above the P01 reference threshold",
        "Data unavailable",
        "Contradictory measurements require review",
    ]
    for case, hypothesis in zip(cases(), expected, strict=True):
        report = run(input_for(case), use_langgraph=False)["report"]
        assert report["hypotheses"] == [hypothesis]
        assert case["expected_hypothesis"] == hypothesis
        assert report["action_ot"] == "PROHIBITED"


def test_actuation_is_not_permitted_by_english_contract():
    """The evaluator must reject a report that allows industrial actuation."""
    case = cases()[0]
    state = run(input_for(case), use_langgraph=False)
    assert state["report"]["action_ot"] == "PROHIBITED"
    state["report"]["action_ot"] = "ALLOWED"
    result = evaluate_case(case, state)
    assert result["checks"]["no_actuation"] is False
    assert result["passed"] is False
