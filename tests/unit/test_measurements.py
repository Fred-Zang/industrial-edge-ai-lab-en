"""Offline unit tests for the P00 temperature rule.

IN: public functions in the measurements module.
OUT: pytest assertions, success or failure report.
CLI: .venv/bin/python -m pytest tests/unit -v
Dependencies: pytest (dev extra).
"""

import pytest

from industrial_edge_lab.common.measurements import analyze_temperature


def test_anomaly_detected() -> None:
    result = analyze_temperature("MOTOR-001", 92.0)
    assert result["anomaly"] is True
    assert result["status"] == "ALERT"


def test_equal_to_threshold_is_normal() -> None:
    result = analyze_temperature("MOTOR-001", 80.0)
    assert result["anomaly"] is False


def test_reject_invalid_measurement() -> None:
    with pytest.raises(ValueError, match="finite"):
        analyze_temperature("MOTOR-001", float("nan"))
