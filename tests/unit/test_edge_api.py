"""P02 FastAPI tests without a browser or broker dependency."""

from industrial_edge_lab.edge.api import database_path, events, health, stats
from industrial_edge_lab.edge.store import insert_event, open_store


def test_api_read_only(tmp_path, monkeypatch):
    """Routes return SQL data without running Docker or MQTT."""
    db = tmp_path / "api.sqlite"
    monkeypatch.setenv("EDGE_DB_FILE", str(db))
    assert database_path() == db
    conn = open_store(db)
    insert_event(
        conn,
        dict(
            edge_node_id="EDGE-001",
            machine_id="PUMP-003",
            sequence=2,
            status="NORMAL",
            anomaly=False,
        ),
    )
    conn.close()
    assert health()["status"] == "ok"
    assert stats() == {"total": 1, "alerts": 0}
    assert len(events(limit=5)) == 1
