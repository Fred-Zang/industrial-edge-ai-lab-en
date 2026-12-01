"""Generate synthetic industrial measurements and reproducible anomalies.

IN: machine ID, measurement index, normal|overheat|vibration scenario.
OUT: JSON-serializable dict with UTC timestamp, temperature and vibration.
CLI: python -m industrial_edge_lab.simulator.machines
Dependencies: standard library; no broker required.
Conventions: no real industrial measurements; deterministic algorithm for tests.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone

VALID_FAULTS = {"normal", "overheat", "vibration"}


def generate_measurement(machine_id: str, index: int, fault: str = "normal") -> dict:
    """Create a stable measurement for exact scenario replay.

    Args:
        machine_id: Non-empty ID of the simulated equipment.
        index: Non-negative measurement index.
        fault: Fault scenario to inject.
    Returns:
        Structured measurement with temperatures in degrees Celsius.
    Raises:
        ValueError: If a parameter is outside its allowed domain.
    """
    if not machine_id or not machine_id.strip() or index < 0 or fault not in VALID_FAULTS:
        raise ValueError("Invalid machine_id/index/fault parameter")
    temperature = round(52.0 + (index % 7) * 0.7, 2)
    vibration = round(1.0 + (index % 5) * 0.1, 2)
    if fault == "overheat" and index >= 2:
        temperature = round(91.0 + (index % 3) * 1.5, 2)
    if fault == "vibration" and index >= 2:
        vibration = round(8.5 + (index % 3) * 0.5, 2)
    return {
        "schema_version": 1,
        "machine_id": machine_id,
        "sequence": index,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "temperature_c": temperature,
        "vibration_mm_s": vibration,
        "source": "synthetic",
    }


if __name__ == "__main__":
    print(json.dumps(generate_measurement("MOTOR-001", 3, "overheat"), indent=2))
