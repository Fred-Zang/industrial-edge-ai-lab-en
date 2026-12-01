"""Simulated OTA installation and SHA-256 verification with atomic rollback.

CLI: imported by fleet.agent; demonstration through Makefile commands.
Dependencies: standard library only. IN: HTTP JSON manifest, local state, release path.
OUT: atomic local JSON release, healthy/rolled_back decision and caller logs.
No binary download or execution and no Docker access: controlled simulation.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path


def install_release(release: dict, target: Path, previous_version: str) -> dict:
    """Verify the digest and health check before replacing the active artifact.

    Verification precedes replacement: a rejected release leaves the previous version
    and installed file unchanged. Renaming replaces the JSON file atomically.
    IN: release with payload/sha256, writable path, current version.
    OUT: {status,actual_version,reason}. Failure does not raise a domain exception.
    """
    version = release.get("version", "")
    payload = release.get("payload", "")
    checksum = release.get("sha256", "")
    if not isinstance(payload, str) or not isinstance(checksum, str):
        return {
            "status": "rolled_back",
            "actual_version": previous_version,
            "reason": "bad_manifest",
        }
    if hashlib.sha256(payload.encode("utf-8")).hexdigest() != checksum:
        return {
            "status": "rolled_back",
            "actual_version": previous_version,
            "reason": "sha256_mismatch",
        }
    try:
        content = json.loads(payload)
    except json.JSONDecodeError:
        return {
            "status": "rolled_back",
            "actual_version": previous_version,
            "reason": "invalid_json",
        }
    if (
        not isinstance(content, dict)
        or content.get("schema_version") != 1
        or content.get("application") != "industrial-edge-runtime"
        or content.get("version") != version
    ):
        return {
            "status": "rolled_back",
            "actual_version": previous_version,
            "reason": "incompatible_artifact",
        }
    if content.get("healthcheck_pass") is not True:
        return {
            "status": "rolled_back",
            "actual_version": previous_version,
            "reason": "healthcheck_failed",
        }
    target.parent.mkdir(parents=True, exist_ok=True)
    staging = target.with_suffix(target.suffix + ".staging")
    staging.write_text(payload, encoding="utf-8")
    staging.replace(target)
    return {"status": "healthy", "actual_version": version, "reason": "verified_and_installed"}
