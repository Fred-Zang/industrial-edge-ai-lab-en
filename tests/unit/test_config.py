"""Test explicit .env file loading in an isolated directory.

IN: temporary file provided by pytest.
OUT: assertions about configuration values and expected errors.
CLI: .venv/bin/python -m pytest tests/unit/test_config.py -v
Dependencies: pytest; no external service.
"""

import pytest

from industrial_edge_lab.common.config import load_config, read_dotenv


def test_dotenv_reader(tmp_path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("# example\nAPP_ENV=test\nEDGE_NODE_COUNT=2\n", encoding="utf-8")
    assert read_dotenv(env_file)["APP_ENV"] == "test"


def test_invalid_count(tmp_path, monkeypatch) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("EDGE_NODE_COUNT=0\n", encoding="utf-8")
    monkeypatch.delenv("EDGE_NODE_COUNT", raising=False)
    with pytest.raises(ValueError, match="between"):
        load_config(env_file)
