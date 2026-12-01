"""Verify that the JSONL archive contains a test event.

IN: temporary directory and synthetic local configuration.
OUT: assertion on an archived JSONL object.
CLI: .venv/bin/python -m pytest tests/unit/test_logging.py -v
Dependencies: pytest and the standard library.
"""

import json
from dataclasses import replace

from industrial_edge_lab.common.config import load_config
from industrial_edge_lab.common.logging_setup import configure_logging


def test_jsonl_archiving(tmp_path) -> None:
    config = replace(load_config(), log_dir=tmp_path, log_level="INFO")
    logger = configure_logging("unit-test", config)
    logger.info("verification", extra={"correlation_id": "t-42"})
    record = json.loads((tmp_path / "unit-test.jsonl").read_text(encoding="utf-8"))
    assert record["correlation_id"] == "t-42"
    assert record["message"] == "verification"
