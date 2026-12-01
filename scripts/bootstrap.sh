#!/usr/bin/env bash
# Install the lab in an isolated environment without starting any services.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
if [[ ! -x .venv/bin/python ]]; then
  python3 -m venv .venv
fi
.venv/bin/python -c 'import sys; assert sys.version_info >= (3, 10), "Python 3.10+ required"'
# Optionally use a constraints file to reproduce an installation.
args=()
if [[ -n "${LAB_CONSTRAINTS:-}" ]]; then
  args=(-c "$LAB_CONSTRAINTS")
fi
# Upgrade pip inside the isolated environment before installing dependencies.
.venv/bin/python -m pip install --upgrade "${args[@]}" pip
.venv/bin/python -m pip install "${args[@]}" -e '.[dev,opcua]'
.venv/bin/python -m pip check
if [[ ! -e .env ]]; then cp .env.example .env; fi
mkdir -p logs data reports/R02
.venv/bin/python --version
