"""Public portal contracts: static assets, evidence and publication boundary."""

import html
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PORTAL = ROOT / "portal"


def test_static_portal_contract():
    result = subprocess.run(
        [sys.executable, "scripts/validate_portal.py", "--static-only"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_public_evidence_is_historical():
    evidence = json.loads((PORTAL / "evidence.json").read_text())
    assert evidence["unit_tests"] == 118
    assert evidence["checks_total"] == evidence["checks_passed"] == 22
    assert evidence["benchmark"]["remote_langsmith"] == "not_run"
    assert evidence["date"] == "2026-11-26"


def test_both_e2e_scenarios_are_separate_and_safe():
    scenarios = json.loads((PORTAL / "evidence.json").read_text())["scenarios"]
    assert set(scenarios) == {"mqtt", "opcua"}
    assert all(not scenario["actions_enabled"] for scenario in scenarios.values())
    assert all(scenario["model_version"] == "ml-v0.5.0" for scenario in scenarios.values())


def test_mermaid_sources_are_embedded_and_available():
    page = (PORTAL / "index.html").read_text()
    sources = list((PORTAL / "diagrams").glob("*.mmd"))
    assert len(sources) == 6
    for source in sources:
        assert html.escape(source.read_text()) in page
        assert source.with_suffix(".svg").is_file()


def test_pages_uploads_only_the_public_site():
    workflow = (ROOT / ".github/workflows/pages.yml").read_text()
    assert "path: portal\n" in workflow
    assert "--static-only" in workflow
    assert "docs/private" not in workflow
    assert "--directory portal" in (ROOT / "Makefile").read_text()


def test_portal_discloses_limits():
    page = (PORTAL / "index.html").read_text()
    assert "No generative LLM" in page
    assert "remote service has not been rerun" in page
    assert "No industrial qualification status" in page
    assert "not automatically connected to the broker" in page


def test_english_portal_evidence_is_separate():
    evidence = json.loads((PORTAL / "evidence.json").read_text())
    english = evidence["english_validation"]
    page = (PORTAL / "index.html").read_text()
    assert '<html lang="en">' in page
    assert english["tests_passed"] >= 135
    assert english["delivery_checks_passed"] == english["delivery_checks_total"] == 22
    assert english["release_checks_passed"] == english["release_checks_total"] == 12
    assert english["coverage"]["stage"] == "EN05"
    assert english["privacy"] == {"forbidden_paths": 0, "signature_hits": 0}
    assert english["no_ot_actuation"] is True
    assert english["remote_langsmith"] == "not_run"
    assert english["wsl2"] == "not_tested"
    delivery = evidence["english_public_delivery"]
    assert english["github_ci"] == delivery["ci"]["status"] == "passed"
    assert english["github_pages"] == delivery["pages"]["status"] == "deployed"
    assert delivery["reference_commit"].startswith("9881674")
    assert delivery["reference_commit"][:7] in page
    assert str(english["tests_passed"]) in page
    assert english["date"] in page
