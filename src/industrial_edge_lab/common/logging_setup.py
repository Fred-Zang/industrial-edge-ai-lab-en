"""Configure console logging and rotating JSONL event archives.

IN: component name, LabConfig, optional correlation ID.
OUT: Python logger writing to stdout and logs/<component>.jsonl.
CLI: python -m industrial_edge_lab.common.logging_setup
Dependencies: standard library and local LabConfig.
Effects: create logs/ and write a demo event when invoked directly.

Never include secrets or real industrial payloads in log messages.
"""

from __future__ import annotations

import json
import logging
import re
import sys
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler

from industrial_edge_lab.common.config import LabConfig, load_config


class JsonLineFormatter(logging.Formatter):
    """Render each event as a JSON object for external tools."""

    def format(self, record: logging.LogRecord) -> str:
        """Serialize the log record and correlation ID as JSON."""
        payload = {
            "time": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "correlation_id": getattr(record, "correlation_id", "-"),
            "message": record.getMessage(),
        }
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


def configure_logging(component: str, config: LabConfig | None = None) -> logging.Logger:
    """Create two handlers without duplicates across repeated Spyder runs.

    Args:
        component: Stable identifier used as the log filename.
        config: Optional configuration; defaults to loading the local .env file.
    Returns:
        Logger with console output and a 1 MiB JSONL archive, with 3 backups.
    Raises:
        ValueError: If the component name is unsafe for a path.
    """
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", component):
        raise ValueError("Invalid component name")
    effective = config if config is not None else load_config()
    effective.log_dir.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger(f"edge_lab.{component}")
    logger.setLevel(getattr(logging, effective.log_level))
    logger.propagate = False
    # Remove existing handlers to avoid duplicate logs in Spyder.
    for handler in logger.handlers[:]:
        logger.removeHandler(handler)
        handler.close()
    console = logging.StreamHandler(sys.stdout)
    console.setFormatter(
        logging.Formatter("%(asctime)s | %(levelname)-7s | %(name)s | %(message)s")
    )
    archive = RotatingFileHandler(
        effective.log_dir / f"{component}.jsonl",
        maxBytes=1024 * 1024,
        backupCount=3,
        encoding="utf-8",
    )
    archive.setFormatter(JsonLineFormatter())
    logger.addHandler(console)
    logger.addHandler(archive)
    return logger


if __name__ == "__main__":
    configure_logging("p00").info(
        "Console and JSONL logging demonstration", extra={"correlation_id": "p00-cli"}
    )
