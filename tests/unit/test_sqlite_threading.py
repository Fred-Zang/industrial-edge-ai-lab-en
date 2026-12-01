"""SQLite/MQTT regression: open the store in the thread that uses it.

IN: temporary database and synthetic events; OUT: two persisted inserts
     and one ignored duplicate, without ProgrammingError.
CLI: python -m pytest -q tests/unit/test_sqlite_threading.py
Dependencies: standard Python and pytest; no Docker connection required.
"""

from concurrent.futures import ThreadPoolExecutor

from industrial_edge_lab.edge.store import counts, insert_event, open_store


def test_sqlite_connection_lifetime_within_worker_thread(tmp_path):
    """Verify the MQTT callback pattern with independent connections."""
    db_path = tmp_path / "threaded.sqlite"

    def persist(sequence: int) -> bool:
        # Simulate the Paho callback running in its network thread.
        connection = open_store(db_path)
        try:
            event = {
                "edge_node_id": "EDGE-001",
                "machine_id": "MOTOR-001",
                "run_id": "test-p02-fix",
                "sequence": sequence,
                "status": "NORMAL",
                "anomaly": False,
            }
            return insert_event(connection, event)
        finally:
            connection.close()

    with ThreadPoolExecutor(max_workers=1) as executor:
        assert executor.submit(persist, 1).result() is True
        assert executor.submit(persist, 1).result() is False
        assert executor.submit(persist, 2).result() is True

    # Reading from the main thread uses a separate connection.
    connection = open_store(db_path)
    try:
        assert counts(connection)["total"] == 2
    finally:
        connection.close()
