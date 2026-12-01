"""Read local configuration shared by VS Code, Spyder and services.

IN: optional .env path and process environment variables.
OUT: immutable LabConfig dataclass with absolute paths and validated values.
CLI: python -m industrial_edge_lab.common.config
Dependencies: Python 3.10+ standard library; no API or network connection.
Effects: no writes; print non-secret configuration when invoked as a CLI.

Explicit loading avoids dependence on Spyder's working directory.
When a key is defined in both places, the process environment variable
takes precedence over the .env file value.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def read_dotenv(path: Path) -> dict[str, str]:
    """Read KEY=VALUE lines without executing code or modifying the environment.

    Args:
        path: Path to the optional .env file.
    Returns:
        Dictionary of stripped strings, without printing sensitive values.
    Raises:
        ValueError: If a non-empty line does not have the KEY=VALUE form.
    """
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        text = line.strip()
        if not text or text.startswith("#"):
            continue
        if "=" not in text:
            raise ValueError(f"Invalid configuration: {path.name}, line {number}")
        key, value = text.split("=", 1)
        key = key.strip()
        if not key.isidentifier():
            raise ValueError(f"Invalid variable name: line {number}")
        # The example configuration does not use multiline values.
        values[key] = value.strip().strip('"').strip("'")
    return values


def resolve_directory(root: Path, value: str) -> Path:
    """Resolve an absolute or relative directory from the repository root."""
    directory = Path(value).expanduser()
    return (directory if directory.is_absolute() else root / directory).resolve()


@dataclass(frozen=True)
class LabConfig:
    """Validated configuration independent of the current working directory."""

    root: Path
    app_env: str
    log_level: str
    log_dir: Path
    data_dir: Path
    edge_node_count: int


def load_config(env_file: Path | None = None) -> LabConfig:
    """Combine .env and environment settings, then validate the P00 values.

    Args:
        env_file: Alternative file for tests and Spyder.
    Returns:
        Immutable LabConfig instance.
    Raises:
        ValueError: If the node count or log level is invalid.
    """
    selected = env_file if env_file is not None else ROOT / ".env"
    file_values = read_dotenv(selected)

    def setting(key: str, fallback: str) -> str:
        """Prefer the environment, then the local file, then the default value."""
        return os.environ.get(key, file_values.get(key, fallback))

    level = setting("LOG_LEVEL", "DEBUG").upper()
    if level not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
        raise ValueError("LOG_LEVEL must be DEBUG, INFO, WARNING, ERROR or CRITICAL")
    try:
        count = int(setting("EDGE_NODE_COUNT", "3"))
    except ValueError as exc:
        raise ValueError("EDGE_NODE_COUNT must be an integer") from exc
    if count < 1 or count > 100:
        raise ValueError("EDGE_NODE_COUNT must be between 1 and 100")
    return LabConfig(
        root=ROOT,
        app_env=setting("APP_ENV", "local"),
        log_level=level,
        log_dir=resolve_directory(ROOT, setting("LOG_DIR", "./logs")),
        data_dir=resolve_directory(ROOT, setting("DATA_DIR", "./data")),
        edge_node_count=count,
    )


if __name__ == "__main__":
    config = load_config()
    print(f"APP_ENV={config.app_env}; LOG_LEVEL={config.log_level}")
    print(f"LOG_DIR={config.log_dir}; DATA_DIR={config.data_dir}")
    print(f"EDGE_NODE_COUNT={config.edge_node_count}")
