"""P01 archive validation tests, executable with pytest."""

import json

import pytest

from industrial_edge_lab.common.archive_check import ArchiveInvalid, event_count, main


def test_absent_before_start(tmp_path):
    """A missing archive before startup yields an initial count of zero."""
    assert event_count(tmp_path / "absent.jsonl", allow_missing=True) == 0
    assert main(["check", str(tmp_path / "absent.jsonl"), "0"]) == 2


def test_valid_archive(tmp_path):
    """The counter recognizes a valid event and a new measurement."""
    path = tmp_path / "events.jsonl"
    path.write_text(
        json.dumps({"machine_id": "MOTOR-001", "sequence": 1, "status": "ALERT"}) + "\n"
    )
    assert event_count(path) == 1
    assert main(["check", str(path), "0"]) == 0
    assert main(["check", str(path), "1"]) == 1


def test_invalid_json_is_rejected(tmp_path):
    """An existing but unreadable file must not produce a false PASS."""
    path = tmp_path / "events.jsonl"
    path.write_text("{invalid-json}\n")
    with pytest.raises(ArchiveInvalid):
        event_count(path)
    assert main(["check", str(path), "0"]) == 2


def test_invalid_schema_is_rejected(tmp_path):
    """A JSON line is not counted unless it contains the required fields."""
    path = tmp_path / "events.jsonl"
    path.write_text('{"message": "ok"}\n')
    with pytest.raises(ArchiveInvalid):
        event_count(path)


def test_legacy_archive_status_is_rejected(tmp_path):
    """Do not silently treat an old archive as an English event stream."""
    path = tmp_path / "legacy.jsonl"
    path.write_text('{"machine_id":"MOTOR-001","sequence":1,"status":"ALERTE"}\n')
    with pytest.raises(ArchiveInvalid, match="Invalid status"):
        event_count(path)
