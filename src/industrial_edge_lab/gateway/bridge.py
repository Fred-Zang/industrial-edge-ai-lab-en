"""P10 OPC UA acquisition followed by MQTT transport using the P01 schema.

No OPC UA writes, machine commands or access to real OT equipment.
Quality, value and freshness errors prevent publication.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import math
import os
import signal
from datetime import datetime, timezone
from uuid import uuid4

from industrial_edge_lab.opcua.client import read_snapshot
from industrial_edge_lab.opcua.model import MACHINE_IDS

LOG = logging.getLogger(__name__)
TOPIC_PREFIX = "industrial/v1"


def normalize(
    snapshot: dict, sequence: int, run_id: str, now: datetime | None = None, max_age_s: float = 30.0
) -> dict:
    """Convert an OPC UA reading into validated P01 telemetry.

    `sequence` and `run_id` identify the gateway publication, while
    `opcua_sequence` records the generation of the simulated source.
    """
    if type(sequence) is not int or sequence < 0 or not run_id:
        raise ValueError("Invalid publication identifier")
    machine_id = snapshot.get("machine_id")
    tags = snapshot.get("tags")
    if machine_id not in MACHINE_IDS or not isinstance(tags, dict):
        raise ValueError("Invalid machine or OPC UA tags")
    if snapshot.get("source") != "OPC_UA_SIMULATED":
        raise ValueError("Unauthorized OPC UA source")
    if tags.get("Quality") != "SIMULATED_GOOD":
        raise ValueError("Invalid OPC UA quality")
    opcua_sequence = tags.get("Sequence")
    if type(opcua_sequence) is not int or opcua_sequence < 0:
        raise ValueError("Invalid OPC UA sequence")
    values = {}
    for field, tag in (("temperature_c", "TemperatureC"), ("vibration_mm_s", "VibrationMmS")):
        value = tags.get(tag)
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
        ):
            raise ValueError(f"Invalid numeric tag: {tag}")
        values[field] = float(value)
    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None:
        raise ValueError("Reference clock has no timezone")
    timestamp = tags.get("TimestampUTC")
    if not isinstance(timestamp, str):
        raise ValueError("Invalid OPC UA timestamp")
    try:
        parsed = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("Cannot parse OPC UA timestamp") from exc
    if parsed.tzinfo is None:
        raise ValueError("OPC UA timestamp has no timezone")
    age = (current - parsed).total_seconds()
    if age < -5 or age > max_age_s:
        raise ValueError(f"Stale or future OPC UA measurement: {age:.1f}s")
    return {
        "schema_version": 1,
        "machine_id": machine_id,
        "sequence": sequence,
        "run_id": run_id,
        "timestamp": parsed.isoformat(),
        **values,
        "source": "opcua_p11_simulated",
        "opcua_sequence": opcua_sequence,
        "opcua_quality": tags["Quality"],
        "opcua_fault_mode": tags.get("FaultMode"),
    }


async def collect(url: str, sequence: int, run_id: str) -> list[dict]:
    """Read all three machines without writing; reject incomplete cycles."""
    records = []
    for machine_id in MACHINE_IDS:
        reading = await read_snapshot(url, machine_id)
        records.append(normalize(reading, sequence, run_id))
    return records


async def run(url: str, mqtt_host: str, mqtt_port: int, interval: float) -> None:
    """Publish snapshots to Mosquitto with QoS 1 and network reconnection."""
    import paho.mqtt.client as mqtt

    if not (0.3 <= interval <= 60) or not (1 <= mqtt_port <= 65535):
        raise ValueError("Invalid interval or port")
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop.set)
        except NotImplementedError:
            pass
    client = mqtt.Client(
        mqtt.CallbackAPIVersion.VERSION2, client_id=f"p11-opcua-bridge-{uuid4().hex[:10]}"
    )
    connected = asyncio.Event()

    def on_connect(_client, _userdata, _flags, reason_code, _properties):
        """Signal the MQTT connection to the asyncio loop in a thread-safe manner."""
        if not reason_code.is_failure:
            loop.call_soon_threadsafe(connected.set)
        else:
            LOG.error("MQTT connection refused: %s", reason_code)

    def on_disconnect(_client, _userdata, _flags, _reason_code, _properties):
        """Reset the connection signal from the MQTT thread."""
        loop.call_soon_threadsafe(connected.clear)

    client.on_connect = on_connect
    client.on_disconnect = on_disconnect
    client.reconnect_delay_set(min_delay=1, max_delay=10)
    run_id = f"p11-{uuid4().hex}"
    sequence = 0
    try:
        # Retry the initial connection; the client handles subsequent reconnections.
        while not stop.is_set():
            try:
                await asyncio.to_thread(client.connect, mqtt_host, mqtt_port, 30)
                break
            except OSError as exc:
                LOG.warning("Broker unavailable: %s", exc)
                try:
                    await asyncio.wait_for(stop.wait(), timeout=2)
                except TimeoutError:
                    continue
        if stop.is_set():
            return
        client.loop_start()
        while not stop.is_set():
            if not connected.is_set():
                LOG.warning("MQTT offline: no publication")
            else:
                try:
                    records = await collect(url, sequence, run_id)
                    # Read all machines successfully before publishing.
                    for item in records:
                        topic = f"{TOPIC_PREFIX}/{item['machine_id']}/telemetry"
                        info = client.publish(topic, json.dumps(item, allow_nan=False), qos=1)
                        if info.rc != mqtt.MQTT_ERR_SUCCESS:
                            raise RuntimeError(f"MQTT publication failed: {info.rc}")
                        await asyncio.to_thread(info.wait_for_publish, 5)
                        if not info.is_published():
                            raise RuntimeError("MQTT ACK not received")
                        LOG.info("PUB %s seq=%s T=%.2f", topic, sequence, item["temperature_c"])
                    sequence += 1
                except (OSError, ValueError, RuntimeError, TimeoutError) as exc:
                    LOG.warning("Skipped or partial cycle: %s", exc)
            try:
                await asyncio.wait_for(stop.wait(), timeout=interval)
            except TimeoutError:
                pass
    finally:
        client.disconnect()
        client.loop_stop()
        LOG.info("Gateway stopped")


def main() -> None:
    """Start the gateway with explicit network parameters."""
    parser = argparse.ArgumentParser(description="P11: read OPC UA and publish to MQTT")
    parser.add_argument(
        "--url", default=os.getenv("P11_OPCUA_URL", "opc.tcp://127.0.0.1:4840/edge-ai-lab/p10/")
    )
    parser.add_argument("--mqtt-host", default=os.getenv("MQTT_HOST", "127.0.0.1"))
    parser.add_argument("--mqtt-port", type=int, default=int(os.getenv("MQTT_PORT", "1883")))
    parser.add_argument("--interval", type=float, default=2.5)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    asyncio.run(run(args.url, args.mqtt_host, args.mqtt_port, args.interval))


if __name__ == "__main__":
    main()
