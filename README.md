# Industrial Edge AI Lab — English edition

[![MIT License](https://img.shields.io/badge/license-MIT-2ea44f)](LICENSE)
[![CI](https://github.com/Fred-Zang/industrial-edge-ai-lab-en/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Fred-Zang/industrial-edge-ai-lab-en/actions/workflows/ci.yml)
[![Pages](https://github.com/Fred-Zang/industrial-edge-ai-lab-en/actions/workflows/pages.yml/badge.svg?branch=main)](https://github.com/Fred-Zang/industrial-edge-ai-lab-en/actions/workflows/pages.yml)

**From industrial telemetry to supervised diagnostics, close to the equipment.**

An independent personal learning project, not affiliated with any industrial vendor. All measurements are synthetic; no real industrial commands are executed. This English edition derives from the French v1.0.0 baseline and has an independent data contract and Docker project.

## Explore the lab

The [static portal](docs/portal.md) describes the architecture, experimental evidence, technology coverage and glossary. Serve it locally with `make serve`. The English portal presents local English validation separately from historical French evidence. The author confirmed the English portal display on native Linux at EN04. Explore the [public interactive portal](https://zang-iaconsulting.com/industrial-edge-ai-lab-en/).

## Verified results

| Indicator | English local validation (EN05 final acceptance) — December 1, 2026 |
|---|---:|
| Python tests | 135/135 |
| Agentic AI acceptance checks | 7/7 |
| Delivery checks | 22/22 |
| Portal acceptance checks | 5/5 |
| Final release acceptance checks | 12/12 |
| Mypy | 0 errors in 44 source files |
| Ruff | Lint and formatting passed (79 files formatted) |
| Bandit | Security gate passed (EN05); EN02-F reported 0 medium/high, 1 low |
| pip-audit | No known vulnerabilities reported for audited packages |
| Docker acquisition scenarios | 2/2: MQTT and OPC UA |
| Local LangGraph benchmark | 5/5 |

EN05 measured 66.00% combined line and branch coverage (67.80% statements, 59.03% branches). Historical French coverage was 65.74%. The targeted privacy scan found zero matching forbidden paths and zero matching secret signatures; this is not exhaustive. The English results are local observations, not industrial certification. The independent public snapshot reproduced these local results at EN06-B. On December 1, 2026, [CI #1](https://github.com/Fred-Zang/industrial-edge-ai-lab-en/actions/runs/46637445872) passed in 2 min 15 s and [Pages #2](https://github.com/Fred-Zang/industrial-edge-ai-lab-en/actions/runs/46637701079) deployed in 26 s, both on commit `9881674`. These observations refer to that commit; subsequent revisions require their own checks. Remote LangSmith evaluation and actual WSL 2 qualification remain pending.

[Evidence history](docs/release-status.md) · [Data contract](docs/data-contract.md)

## Architecture

```mermaid
flowchart LR
  S[MQTT simulator] --> B[MQTT broker]
  P[Virtual OPC UA server] --> G[Read-only gateway] --> B
  B --> E[Python Edge rules and CPU inference] --> D[(SQLite)] --> A[REST API] --> V[Dashboard]
```

The two acquisition modes are tested separately. The MQTT broker decouples producers from consumers. Python validates measurements, applies rules and runs a lightweight CPU model. SQLite persists events and FastAPI exposes them to the read-only dashboard.

| Experiment | Behavior |
|---|---|
| LangGraph | Deterministic graph, abstention when evidence is insufficient, real interruption for human review. |
| LangChain Core | Explicit read-only evidence tool; no generative LLM required. |
| Edge fleet | Three virtual agents, local Control Plane, synchronization and simulated OTA updates. |

The diagnostic is triggered separately in memory, not automatically subscribed to MQTT. The outbox uses independent synthetic events rather than automatic ingestion of telemetry. See [architecture](docs/architecture.md) and [Agentic AI](docs/agentic-ai.md).

## Quick start (Linux / WSL 2 target)

Requirements: Git, Make, Python 3.12 recommended (package declares 3.10+), venv, Internet access for dependencies and images, and Docker Compose (modern `docker compose` command) for integration. See the [development environment guide](docs/development-environment.md) for native Linux and WSL 2 setup and the limits of platform validation.

```bash
make doctor
make install
make lint
make format-check
make types-all
make test
make benchmark
```

The bootstrap creates a local `.venv`, upgrades pip within it, and installs the project and its `dev` and `opcua` extras from `pyproject.toml`. No duplicate requirements file is needed. Stop other services using the required ports first. Choose one acquisition source at a time:

```bash
make up          # MQTT simulation
make demo        # Inspect data and services
make down        # Stop the lab
```

```bash
make up-opcua    # OPC UA simulation and MQTT gateway
make demo
make down
```

After startup: dashboard `http://127.0.0.1:8008/`, Edge API `http://127.0.0.1:8002/docs`, Control Plane `http://127.0.0.1:8003/docs`.

```bash
make diagnostic-demo
make validate-delivery
make portal
make serve        # Local portal: http://127.0.0.1:8080/ (Ctrl+C to stop)
```

Docker validation uses fresh data and stops its own containers. `make down` does not delete ordinary runtime data. The English edition uses `data/runtime-en/` for ordinary Compose runs and new standalone Edge database/archive names. Do not mix French and English runtime data or run both editions simultaneously on the same host ports.

## Documentation and maintenance

| Resource | Content |
|---|---|
| [Development environment](docs/development-environment.md) | Linux, WSL 2 and installation |
| [Architecture](docs/architecture.md) | Flows, components and interfaces |
| [Agentic AI](docs/agentic-ai.md) | Diagnostics, evaluation and limits |
| [Software engineering](docs/software-engineering.md) | Quality, security and tests |
| [Deployment](docs/deployment.md) | Services and Docker validation |
| [Data contract](docs/data-contract.md) | English values and legacy data protection |
| [Maintenance](docs/maintenance.md) | Modules, interfaces and related tests |
| [Architecture decisions](docs/decisions/) | 14 historical ADRs |
| [Portal](docs/portal.md) | Static site and diagram maintenance |
| [Publication](docs/publication.md) | Delivery and publication process |

## GitHub automation

Two separate workflows are supplied: `ci.yml` checks quality, Python dependency vulnerabilities and integration, while `pages.yml` validates and publishes only `portal/`. Both workflows passed on the initial English public commit; their badges show the current workflow status, while the evidence history identifies the measured runs. Static site publication is not industrial deployment of the Python services. GHCR and application CD have not been validated.

## Limits and license

Experimental prototype, not production-qualified: anonymous MQTT, demonstration credentials, in-memory LangGraph state, a synthetic model not calibrated on real data, and dependencies not locked across platforms. TLS, authentication, OT/IT segmentation, performance, signed deployment and real rollback need further work. GPU, computer vision, generative LLMs and remote LangSmith evaluation of this edition are outside the validated scope.

Original code under the [MIT license](LICENSE). Third-party components retain their own licenses; a full review remains necessary before distributing container images or bundled dependencies.
