"""Compute a deterministic thermal measurement for initial tests and Spyder.

IN: machine ID, temperature in degrees Celsius, optional threshold.
OUT: inspectable dictionary (machine, temperature, threshold, anomaly, status).
CLI: python -m industrial_edge_lab.common.measurements
Dependencies: standard library; no sensor or model required.
Effects: none, except printing the result when invoked directly.
"""

from __future__ import annotations

from math import isfinite


def analyze_temperature(machine_id: str, temperature_c: float, threshold_c: float = 80.0) -> dict:
    """Classify a sample using a test rule rather than an AI model.

    Args:
        machine_id: Non-empty ID of a simulated machine.
        temperature_c: Finite temperature in degrees Celsius.
        threshold_c: Finite strict trigger threshold.
    Returns:
        Deterministic diagnostic dictionary for inspection in Spyder.
    Raises:
        ValueError: Empty ID or non-finite temperature/threshold.
    """
    if not machine_id.strip():
        raise ValueError("machine_id must not be empty")
    if not isfinite(temperature_c) or not isfinite(threshold_c):
        raise ValueError("Temperature and threshold must be finite")
    anomaly = temperature_c > threshold_c
    return {
        "machine_id": machine_id,
        "temperature_c": temperature_c,
        "threshold_c": threshold_c,
        "anomaly": anomaly,
        "status": "ALERT" if anomaly else "NORMAL",
    }


if __name__ == "__main__":
    print(analyze_temperature("MOTOR-001", 92.0))
