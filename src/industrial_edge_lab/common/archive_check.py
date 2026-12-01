"""Strict JSONL archive validation for P01 Docker tests.

IN: JSONL path, pre-start line count and validation mode.
OUT: event count (snapshot) or new event count (check).
CLI: python -m industrial_edge_lab.common.archive_check snapshot PATH
      python -m industrial_edge_lab.common.archive_check check PATH BASELINE
Dependencies: Python standard library only.
Exit codes: 0 success, 1 pending (no new event), 2 read/schema error.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


class ArchiveInvalid(ValueError):
    """Indicate an unreadable archive or an invalid event."""


def event_count(path: Path, *, allow_missing: bool = False) -> int:
    """Validate JSON lines and count persisted events.

    Args:
        path: Persistent archive shared between Docker and the host.
        allow_missing: Allow a missing archive before the first start.
    Returns:
        Number of non-empty lines containing valid events.
    Raises:
        ArchiveInvalid: Unexpected missing file, I/O error or invalid JSON.
    """
    if not path.is_file():
        if allow_missing and not path.exists():
            return 0
        raise ArchiveInvalid(f"Missing or non-regular archive: {path}")

    count = 0
    try:
        with path.open(encoding="utf-8") as stream:
            for line_number, line in enumerate(stream, 1):
                if not line.strip():
                    raise ArchiveInvalid(f"Empty line in {path}, line {line_number}")
                try:
                    event = json.loads(line)
                except json.JSONDecodeError as exc:
                    raise ArchiveInvalid(f"Invalid JSON at line {line_number}: {exc}") from exc
                if not isinstance(event, dict):
                    raise ArchiveInvalid(f"Event is not an object at line {line_number}")
                if not isinstance(event.get("machine_id"), str) or not event["machine_id"]:
                    raise ArchiveInvalid(f"Missing machine_id at line {line_number}")
                if isinstance(event.get("sequence"), bool) or not isinstance(
                    event.get("sequence"), int
                ):
                    raise ArchiveInvalid(f"Invalid sequence at line {line_number}")
                if event.get("status") not in ("NORMAL", "ALERT"):
                    raise ArchiveInvalid(f"Invalid status at line {line_number}")
                count += 1
    except OSError as exc:
        raise ArchiveInvalid(f"Cannot read {path}: {exc}") from exc
    return count


def main(argv: list[str] | None = None) -> int:
    """Provide a deterministic CLI for the Bash test script."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("snapshot", "check"))
    parser.add_argument("archive", type=Path)
    parser.add_argument("baseline", type=int, nargs="?", default=0)
    args = parser.parse_args(argv)
    if args.baseline < 0:
        print("[ERROR] Negative baseline", file=sys.stderr)
        return 2
    try:
        count = event_count(args.archive, allow_missing=args.action == "snapshot")
    except ArchiveInvalid as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 2
    if args.action == "snapshot":
        print(count)
        return 0
    difference = count - args.baseline
    if difference <= 0:
        return 1
    print(difference)
    return 0


if __name__ == "__main__":
    sys.exit(main())
