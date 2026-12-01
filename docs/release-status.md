# Delivery status

## Historical French reference — November 26, 2026

- R01: 97 business-logic tests after restructuring; no regression in that scope.
- R02: 102 tests, mandatory quality checks passed; 65% coverage.
- R03: 118 tests, 66% coverage, local LangGraph benchmark 5/5 (initially 4/5).
- R04: 22 checks passed, two Docker E2E scenarios validated, three machines and three Edge agents per scenario. Model `ml-v0.5.0`, no OT actuation, successful cleanup.
- R05: 124 tests passed before final adjustments, according to the historical release record; R05.3 portal visually reviewed. Final automated validation followed in R06.
- R06: 12/12 local checks, 129/129 tests (4.07 s), 65.74% line and branch coverage (66% rounded), Mypy 0 errors across 44 files; Bandit 0 medium/high and 1 low; no known vulnerabilities reported by pip-audit; local benchmark 5/5; both Docker profiles passed. Confidentiality scan found no matches to searched signatures and paths; not exhaustive.

The historical aggregated evidence is in [portal/evidence.json](../portal/evidence.json). These are acceptance observations, not production guarantees.

## Historical French publication

Independent public root commit `04a8f73` (136 files, MIT), CI passed in 2 min 15 s, Pages initially failed before enablement and passed after manual rerun in 30 s. The owner confirmed the portal display. English development started from French release commit `4906611`; these historical remote results do not validate the English edition.

## English edition — EN02-F local validation, December 1, 2026

| Check | Observed result |
|---|---|
| Python tests | 134/134 (1.87 s) |
| Ruff | Lint and formatting passed; 79 files |
| Mypy | 0 errors in 44 source files |
| Local LangGraph benchmark | 5/5 |
| Agentic acceptance | 6/6 |
| Docker delivery acceptance | 18/18, both acquisition profiles and cleanup passed |
| Bandit | 0 medium/high, 1 low |
| pip-audit | No known vulnerabilities found; local unpublished package not audited |
| Static portal | 17 assets; six Mermaid/SVG pairs; historical content |

The demonstration reports `ALERT`, `PROHIBITED`, a real interruption and simulated refusal. The four added contract tests cover legacy SQLite protection, status rejection and report safety. No remote LangSmith run was performed. English final coverage, full release validation, remote CI/Pages and WSL 2 execution remain pending.

## English edition — EN04 local portal validation, December 1, 2026

EN04 passed 135/135 Python tests (1.69 s), seven portal contract tests, Ruff lint and formatting, Mypy across 44 source files, and the five-case local LangGraph benchmark. The four executed portal recipe commands passed. The author confirmed the portal display on native Linux. EN02-F remains the latest security and Docker integration evidence until EN05 is executed. All English remote checks and final coverage remain pending.

## English edition — EN05 final local acceptance, December 1, 2026

| Check | Observed result |
|---|---|
| Python tests | 135/135 |
| Agentic acceptance (R03 report) | 7/7 |
| Docker delivery acceptance (R04 report) | 22/22, including MQTT and OPC UA E2E and cleanup |
| Portal acceptance (R05 report) | 5/5 |
| Final release acceptance (R06 report) | 12/12 |
| Combined line and branch coverage | 66.00% |
| Statement coverage | 67.80% (1133/1671) |
| Branch coverage | 59.03% (255/432) |
| Privacy scan | 0 forbidden paths and 0 secret signature matches in the scanned scope |
| Environment | Linux amd64; Python 3.12.3; pip 26.3; Docker Engine 29.2.1; Docker Compose 5.0.2 |

All recorded release checks passed, including type checking, source security and Python dependency audit. The counts for R03/R04/R05 include aggregate checks not individually printed in the earlier console logs. The full license review is still pending. English GitHub CI, Pages deployment, remote LangSmith evaluation and actual WSL 2 qualification have not yet been demonstrated. These figures are local EN05 evidence, not measurements of a later published commit.

## English public delivery — December 1, 2026

The independent snapshot (`9881674`, 139 tracked files) matched the development tree `5485865274c0b44199b6bdc6d7b54a5be495bfc9`. A fresh installation passed 135 tests and 12/12 release checks, reproducing 66.00% combined coverage. A subsequent pre-push check confirmed the imported package and interpreter belonged to the public snapshot.

| Remote check | Observed result on initial public commit `9881674` |
|---|---|
| [CI #1](https://github.com/Fred-Zang/industrial-edge-ai-lab-en/actions/runs/46637445872) | Passed; 2 min 15 s |
| [Pages #2](https://github.com/Fred-Zang/industrial-edge-ai-lab-en/actions/runs/46637701079) | Passed after enablement and manual rerun; 26 s |
| [Published portal](https://zang-iaconsulting.com/industrial-edge-ai-lab-en/) | Public HTML accessible |

The initial Pages run failed; the successful rerun superseded it. GitHub reported non-blocking Node.js 20 deprecation warnings. CI validates integration; Pages deploys the static portal only. These are historical observations for the initial commit, not proof of subsequent workflow runs.

The installed dependency license metadata was reviewed preliminarily. No obstacle to the planned source-only publication was identified; full legal review and binary/image redistribution review remain pending. No third-party environment or prebuilt image is distributed.

## Limits and industrialization

Full third-party license review remains pending. GHCR, application CD, LLMs, GPU and computer vision are outside the validated scope. Anonymous MQTT and demonstration credentials are for local use only.
