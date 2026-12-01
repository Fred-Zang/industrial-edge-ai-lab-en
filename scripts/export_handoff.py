#!/usr/bin/env python3
"""Export the local project for private review without changing its sources."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PRUNED = {
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
    ".tox",
    ".nox",
    ".cache",
    "node_modules",
    "build",
    "dist",
    ".idea",
    ".vscode",
    ".ipynb_checkpoints",
}
EXCLUDED_NAMES = {
    ".netrc",
    ".pypirc",
    ".npmrc",
    "credentials.json",
    "secrets.json",
    "id_rsa",
    "id_ed25519",
    "id_dsa",
    "id_ecdsa",
}
SECRET_SUFFIXES = {".pem", ".key", ".p12", ".pfx", ".jks", ".kdbx"}


def reason(path: Path, args: argparse.Namespace) -> str | None:
    """Exclude dependencies, common secret files and irrelevant artifacts."""
    name = path.name
    if path.is_symlink():
        return "symbolic link"
    if name in PRUNED or name.endswith((".egg-info", ".dist-info")):
        return "environment, cache or generated metadata"
    if name in EXCLUDED_NAMES or path.suffix.lower() in SECRET_SUFFIXES:
        return "potential secret"
    if (name == ".env" or name.startswith(".env.")) and name not in {
        ".env.example",
        ".env.template",
        ".env.sample",
    }:
        return "potentially sensitive configuration"
    if name in {"secrets", ".ssh", ".aws", ".gnupg"}:
        return "sensitive directory"
    if name.endswith((".pyc", ".pyo", ".swp", "~")):
        return "temporary file"
    if name.lower().endswith(".zip") and "handoff" in name.lower():
        return "previous handoff export"
    if name == "tree.txt" and path.parent == ROOT:
        return "superseded inventory"
    if path.parent == ROOT and name == "logs" and not args.include_logs:
        return "local logs (--include-logs option)"
    if path.parent == ROOT and re.fullmatch(r"run_p\d+\.sh", name) and not args.include_legacy:
        return "legacy launcher (--include-legacy option)"
    if path == ROOT / "data" / "portal-dedupe-backups":
        return "historical portal backups"
    if name.endswith(
        (".sqlite-wal", ".sqlite-shm", ".db-wal", ".db-shm", ".sqlite3-wal", ".sqlite3-shm")
    ):
        return "transient SQLite journal"
    return None


def inventory(args: argparse.Namespace, output: Path, temporary: Path):
    """Inventory local files, including those not tracked by Git."""
    files, directories, excluded, lines = [], [], [], [ROOT.name + "/"]

    def walk(folder: Path, prefix: str = "") -> None:
        entries = sorted(folder.iterdir(), key=lambda p: (not p.is_dir(), p.name.casefold()))
        for index, path in enumerate(entries):
            last = index == len(entries) - 1
            branch = "└── " if last else "├── "
            rel = path.relative_to(ROOT).as_posix()
            why = "archive being created" if path in {output, temporary} else reason(path, args)
            if why is None and not (path.is_dir() or path.is_file()):
                why = "special file"
            label = path.name + ("/" if path.is_dir() and not path.is_symlink() else "")
            lines.append(prefix + branch + label + (f" [EXCLUDED: {why}]" if why else ""))
            if why:
                excluded.append({"path": rel, "reason": why})
            elif path.is_dir():
                directories.append(rel)
                walk(path, prefix + ("    " if last else "│   "))
            else:
                files.append(path)

    walk(ROOT)
    lines.append("\nExcluded subtrees are not traversed.")
    lines.append("tree.txt is generated in the ZIP without modifying the local project.")
    return files, directories, excluded, "\n".join(lines) + "\n"


def git(*args: str) -> str:
    """Preserve Git traceability without requiring Git."""
    try:
        result = subprocess.run(
            ["git", "-C", str(ROOT), *args], capture_output=True, text=True, check=True, timeout=30
        )
        return result.stdout
    except (OSError, subprocess.SubprocessError):
        return "Git information unavailable.\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Output ZIP path")
    parser.add_argument(
        "--include-legacy", action="store_true", help="Include legacy run_pXX.sh launchers"
    )
    parser.add_argument(
        "--include-logs", action="store_true", help="Include local logs after review"
    )
    args = parser.parse_args()
    # Prefer an existing Downloads directory, including the French locale.
    downloads = Path.home() / "Downloads"
    localized_downloads = Path.home() / "Téléchargements"
    if not downloads.is_dir() and localized_downloads.is_dir():
        downloads = localized_downloads
    output = (
        (args.output or downloads / f"{ROOT.name}-HANDOFF-{datetime.now():%Y%m%d-%H%M%S-%f}.zip")
        .expanduser()
        .resolve()
    )
    if output.suffix.lower() != ".zip" or output.exists():
        parser.error("Choose a new .zip output file (overwriting is prohibited).")
    output.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=".handoff-", suffix=".zip", dir=output.parent)
    os.close(fd)
    temporary = Path(temp_name)
    try:
        files, directories, excluded, tree = inventory(args, output, temporary)
        manifest = {}
        prefix = ROOT.name + "/"
        # Hash the actual archived bytes.
        with zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
            for directory in directories:
                archive.writestr(prefix + directory + "/", b"")
            for path in files:
                rel = path.relative_to(ROOT).as_posix()
                before = path.stat()
                digest = hashlib.sha256()
                info = zipfile.ZipInfo.from_file(path, prefix + rel)
                info.compress_type = zipfile.ZIP_DEFLATED
                with path.open("rb") as source, archive.open(info, "w", force_zip64=True) as target:
                    # ZipInfo.from_file preserves Unix script permissions.
                    while chunk := source.read(1024 * 1024):
                        digest.update(chunk)
                        target.write(chunk)
                after = path.stat()
                if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                    raise RuntimeError(f"File changed during export: {rel}")
                manifest[rel] = digest.hexdigest()
            archive.writestr(prefix + "tree.txt", tree)
            manifest["tree.txt"] = hashlib.sha256(tree.encode()).hexdigest()
            archive.writestr(
                "handoff/SHA256.json", json.dumps(manifest, indent=2, ensure_ascii=False)
            )
            archive.writestr(
                "handoff/EXCLUSIONS.json", json.dumps(excluded, indent=2, ensure_ascii=False)
            )
            archive.writestr("handoff/GIT-STATUS.txt", git("status", "--short", "--branch"))
            archive.writestr(
                "handoff/GIT-HISTORY.txt", git("log", "--oneline", "--decorate", "-25")
            )
            archive.writestr("handoff/GIT-TAGS.txt", git("tag", "-n"))
            archive.writestr(
                "handoff/README.txt",
                "Private review export, not intended for direct publication.\nStop services before exporting to stabilize data/.\nCheck secrets, data and file names before sharing.\nName-based exclusions do not guarantee that secrets are absent.\n",
            )
        with zipfile.ZipFile(temporary) as archive:
            bad = archive.testzip()
            if bad:
                raise RuntimeError(f"Corrupted archive: {bad}")
        # The atomic hard link prevents overwriting an existing export.
        os.link(temporary, output)
        print(
            f"[OK] {output}\n[OK] {len(files)} local files, {len(excluded)} exclusions\n[WARNING] Review the ZIP before sharing: data/ and local files are included."
        )
        for name in (
            "data",
            "portal",
            "vendor",
            ".gitignore",
            "compose.p10.yaml",
            "compose.p11.yaml",
        ):
            if not (ROOT / name).exists():
                print(f"[INFO] Missing from the local project: {name}")
    finally:
        temporary.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
