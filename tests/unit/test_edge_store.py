"""P02 SQLite tests: persistence, deduplication, invalid data and reads."""

import sqlite3

import pytest

from industrial_edge_lab.edge.store import SCHEMA, counts, insert_event, last_events, open_store


def sample(seq=1, machine="MOTOR-001"):
    """Create a minimal validated event for unit tests."""
    return dict(
        edge_node_id="EDGE-001",
        machine_id=machine,
        run_id="run-test",
        sequence=seq,
        status="ALERT",
        anomaly=True,
        schema_version=1,
    )


def test_insert_and_duplicate(tmp_path):
    """A duplicate MQTT QoS 1 event must not be stored again."""
    db = tmp_path / "edge.sqlite"
    conn = open_store(db)
    assert insert_event(conn, sample()) is True
    assert insert_event(conn, sample()) is False
    assert counts(conn) == {"total": 1, "alerts": 1}
    conn.close()
    reopened = open_store(db)
    assert counts(reopened)["total"] == 1
    reopened.close()


def test_independent_machines_and_sequences(tmp_path):
    """The deduplication key includes node, machine, session and sequence."""
    conn = open_store(tmp_path / "db.sqlite")
    assert insert_event(conn, sample(1, "MOTOR-001"))
    assert insert_event(conn, sample(1, "MOTOR-002"))
    assert insert_event(conn, sample(2, "MOTOR-001"))
    assert len(last_events(conn)) == 3
    conn.close()


def test_invalid_sequence(tmp_path):
    """Boolean sequence values are explicitly rejected."""
    conn = open_store(tmp_path / "db.sqlite")
    with pytest.raises(ValueError):
        insert_event(conn, sample(True))
    conn.close()


def test_bad_limit(tmp_path):
    """Reject unbounded history queries that could overload the node."""
    conn = open_store(tmp_path / "db.sqlite")
    with pytest.raises(ValueError):
        last_events(conn, 101)
    conn.close()


def test_uniqueness_survives_connection_restart(tmp_path):
    """The SQL constraint persists after closing and reopening the database."""
    db = tmp_path / "db.sqlite"
    conn = open_store(db)
    insert_event(conn, sample())
    conn.close()
    conn = open_store(db)
    assert not insert_event(conn, sample())
    assert counts(conn)["total"] == 1
    conn.close()


def test_legacy_database_is_preserved(tmp_path):
    """Reject the historical constraint without changing its stored data."""
    path = tmp_path / "legacy.sqlite"
    with sqlite3.connect(path) as connection:
        connection.executescript(SCHEMA.replace("'ALERT'", "'ALERTE'"))
        connection.execute(
            """INSERT INTO events
               (edge_node_id, machine_id, sequence, run_id, status, anomaly, payload)
               VALUES ('EDGE-001', 'MOTOR-001', 1, 'legacy', 'ALERTE', 1, '{}')"""
        )
    connection.close()
    original = path.read_bytes()
    with pytest.raises(sqlite3.OperationalError, match="Legacy event schema"):
        open_store(path)
    assert path.read_bytes() == original


def test_legacy_status_rejected_by_english_store(tmp_path):
    """Reject a legacy status and persist the English status normally."""
    connection = open_store(tmp_path / "english.sqlite")
    try:
        with pytest.raises(ValueError, match="Invalid sequence or status"):
            insert_event(connection, {**sample(), "status": "ALERTE"})
        assert insert_event(connection, sample())
        assert last_events(connection)[0]["status"] == "ALERT"
    finally:
        connection.close()
