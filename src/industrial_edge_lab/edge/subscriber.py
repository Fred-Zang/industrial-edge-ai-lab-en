"""Subscribe to MQTT measurements and archive diagnostics locally.

IN: MQTT broker, JSON messages on industrial/v1/+/telemetry, EDGE_NODE_ID.
OUT: Edge JSONL logs, data/edge-events-en.jsonl and data/edge-events-en.sqlite.
CLI: python -m industrial_edge_lab.edge.subscriber
Dependencies: paho-mqtt>=2.1 and processing.py for classification.
Policy: no industrial PLC control; read-only operation.
"""

from __future__ import annotations

import json
import os
import signal
import sqlite3
import threading
from pathlib import Path

import paho.mqtt.client as mqtt

from industrial_edge_lab.common.logging_setup import configure_logging
from industrial_edge_lab.edge.processing import classify_message
from industrial_edge_lab.edge.store import insert_event, open_store
from industrial_edge_lab.ml.model import predict_or_fallback


def append_event(path: Path, event: dict) -> None:
    """Archive an event as one UTF-8 JSON line and flush immediately."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(event, ensure_ascii=False) + "\n")
        stream.flush()


def run() -> None:
    """Subscribe to the industrial topic and persist each valid message."""
    logger = configure_logging("edge_consumer")
    node = os.getenv("EDGE_NODE_ID", "EDGE-001")
    host = os.getenv("MQTT_HOST", "127.0.0.1")
    port = int(os.getenv("MQTT_PORT", "1883"))
    archive = Path(os.getenv("EDGE_EVENT_FILE", "data/edge-events-en.jsonl"))
    database = Path(os.getenv("EDGE_DB_FILE", "data/edge-events-en.sqlite"))
    stop = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda _sig, _frame: stop.set())
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"edge-lab-{node}")
    client.reconnect_delay_set(min_delay=1, max_delay=10)

    def on_connect(client, _userdata, _flags, reason_code, _properties):
        """Subscribe to industrial measurements after a successful MQTT connection."""
        if reason_code.is_failure:
            logger.error("MQTT connection refused: %s", reason_code)
            return
        client.subscribe("industrial/v1/+/telemetry", qos=1)
        logger.info("Connected to broker and subscribed to: industrial/v1/+/telemetry")

    def on_message(_client, _userdata, msg):
        """Validate, classify and persist telemetry received from the broker."""
        try:
            event = classify_message(json.loads(msg.payload.decode("utf-8")))
            event["ml_inference"] = predict_or_fallback(
                os.getenv("EDGE_MODEL_FILE", "data/ml/model-p05.json"),
                event["temperature_c"],
                event["vibration_mm_s"],
            )
            event["edge_node_id"] = node
            event["topic"] = msg.topic
            # The MQTT network loop runs in its own thread. A short-lived
            # SQLite connection stays within the callback thread.
            # This avoids sharing a connection between Python threads.
            connection = open_store(database)
            try:
                inserted = insert_event(connection, event)
            finally:
                connection.close()
            if not inserted:
                logger.info(
                    "Ignored MQTT duplicate: %s seq=%s", event["machine_id"], event["sequence"]
                )
                return
            append_event(archive, event)
            level = logger.warning if event["anomaly"] else logger.info
            level(
                "RX machine=%s seq=%s status=%s reasons=%s",
                event["machine_id"],
                event["sequence"],
                event["status"],
                event["reasons"],
            )
        except (ValueError, KeyError, UnicodeDecodeError, TypeError) as exc:
            logger.error("Rejected MQTT message: %s", exc)
        except (OSError, sqlite3.Error):
            logger.exception("Edge persistence failure")

    client.on_connect = on_connect
    client.on_message = on_message
    logger.info("Starting node %s with archive %s", node, archive)
    while not stop.is_set():
        try:
            client.connect(host, port, keepalive=30)
            break
        except OSError as exc:
            logger.warning("Broker unavailable: %s", exc)
            stop.wait(2)
    if stop.is_set():
        logger.info("Clean shutdown before connection")
        return
    client.loop_start()
    try:
        while not stop.wait(1):
            pass
    finally:
        client.disconnect()
        client.loop_stop()
        logger.info("Edge node shut down cleanly")


if __name__ == "__main__":
    run()
