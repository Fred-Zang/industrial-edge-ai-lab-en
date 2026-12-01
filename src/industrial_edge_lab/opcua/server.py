"""Demonstration OPC UA server with no actuator commands or client writes.

CLI: python -m industrial_edge_lab.opcua.server --host 127.0.0.1 --port 4840
Values are generated in memory and do not come from any physical PLC.
"""

from __future__ import annotations

import argparse
import asyncio
import logging

from industrial_edge_lab.opcua.model import FAULT_MODES, MACHINE_IDS, snapshot

NAMESPACE = "urn:industrial-edge-ai-lab:p10:virtual-plc"
OBJECT_NAME = "VirtualPLC"
VARIABLE_NAMES = (
    "Sequence",
    "TemperatureC",
    "VibrationMmS",
    "SpeedRPM",
    "MotorRunning",
    "Quality",
    "TimestampUTC",
    "FaultMode",
)
LOG = logging.getLogger(__name__)


def initial_values(machine_id: str, sequence: int, mode: str) -> dict[str, object]:
    """Isolate the domain-to-OPC UA mapping to simplify type validation."""
    point = snapshot(machine_id, sequence, mode)
    return {
        "Sequence": point.sequence,
        "TemperatureC": point.temperature_c,
        "VibrationMmS": point.vibration_mm_s,
        "SpeedRPM": point.speed_rpm,
        "MotorRunning": point.motor_running,
        "Quality": point.quality,
        "TimestampUTC": point.timestamp_utc,
        "FaultMode": point.fault_mode,
    }


async def serve(
    host: str = "127.0.0.1", port: int = 4840, interval: float = 2.0, mode: str = "normal"
) -> None:
    """Expose read-only machines; only the server loop updates tags."""
    if mode not in FAULT_MODES:
        raise ValueError("Invalid mode: normal, overheat, vibration")
    if not 1 <= port <= 65535 or not 0.1 <= interval <= 60:
        raise ValueError("Port or interval out of range")
    try:
        from asyncua import Server
    except ImportError as exc:
        raise RuntimeError("Missing asyncua library: run make install") from exc

    server = Server()
    await server.init()
    server.set_endpoint(f"opc.tcp://{host}:{port}/edge-ai-lab/p10/")
    server.set_server_name("Industrial Edge AI Lab - Virtual PLC P10")
    ns = await server.register_namespace(NAMESPACE)
    root = await server.nodes.objects.add_object(ns, OBJECT_NAME)
    nodes = {}
    for machine_id in MACHINE_IDS:
        device = await root.add_object(ns, machine_id)
        variables = {}
        for key, value in initial_values(machine_id, 0, mode).items():
            # Never call set_writable: OPC UA clients remain read-only.
            variables[key] = await device.add_variable(ns, key, value)
        nodes[machine_id] = variables

    LOG.info("Starting OPC UA: %s:%s (machines=%s, mode=%s)", host, port, len(MACHINE_IDS), mode)
    async with server:
        sequence = 0
        while True:
            for machine_id in MACHINE_IDS:
                for key, value in initial_values(machine_id, sequence, mode).items():
                    await nodes[machine_id][key].write_value(value)
            await asyncio.sleep(interval)
            sequence += 1


def main() -> None:
    """Validate parameters before opening the OPC UA port."""
    parser = argparse.ArgumentParser(description="P10 virtual OPC UA PLC (read-only)")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=4840)
    parser.add_argument("--interval", type=float, default=2.0)
    parser.add_argument("--mode", choices=FAULT_MODES, default="normal")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        asyncio.run(serve(args.host, args.port, args.interval, args.mode))
    except KeyboardInterrupt:
        LOG.info("OPC UA server stopped cleanly")


if __name__ == "__main__":
    main()
