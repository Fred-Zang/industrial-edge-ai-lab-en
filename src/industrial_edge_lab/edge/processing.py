"""Validate and classify telemetry messages received by an Edge runtime.

IN: JSON payload with schema_version, machine_id, sequence and measurements.
OUT: event enriched with anomaly, reasons and status.
CLI: python -m industrial_edge_lab.edge.processing
Dependencies: standard library only; no broker connection.
"""

from __future__ import annotations

import json
import math


def classify_message(payload: dict) -> dict:
    """Validate the structure and detect local threshold violations.

    Args:
        payload: Industrial measurement following the P01 telemetry schema.
    Returns:
        Copy of the measurement with anomaly, reasons and status fields.
    Raises:
        ValueError: Invalid schema, non-finite data or negative sequence.
    """
    if not isinstance(payload, dict) or payload.get("schema_version") != 1:
        raise ValueError("Unknown schema version")
    machine_id = payload.get("machine_id")
    sequence = payload.get("sequence")
    if not isinstance(machine_id, str) or not machine_id.strip():
        raise ValueError("Invalid machine ID")
    if isinstance(sequence, bool) or not isinstance(sequence, int) or sequence < 0:
        raise ValueError("Invalid sequence")
    values = {}
    for name in ("temperature_c", "vibration_mm_s"):
        val = payload.get(name)
        if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(val):
            raise ValueError(f"Invalid numeric value: {name}")
        values[name] = float(val)
    reasons = []
    if values["temperature_c"] > 80.0:
        reasons.append("OVERHEAT")
    if values["vibration_mm_s"] > 7.0:
        reasons.append("HIGH_VIBRATION")
    return {
        **payload,
        "anomaly": bool(reasons),
        "reasons": reasons,
        "status": "ALERT" if reasons else "NORMAL",
    }


if __name__ == "__main__":
    from industrial_edge_lab.simulator.machines import generate_measurement

    print(
        json.dumps(
            classify_message(generate_measurement("MOTOR-001", 3, "overheat")),
            indent=2,
            ensure_ascii=False,
        )
    )
