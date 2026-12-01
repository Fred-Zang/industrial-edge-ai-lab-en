# Software quality and reproducibility

Ruff-compliant code may still behave incorrectly: Pytest checks behavior.

| Check | Purpose | Command |
|---|---|---|
| Ruff | Static linting and formatting | `make lint`, `make format-check` |
| Mypy | Type consistency | `make types`, `make types-all` |
| Pytest | Functional contracts | `make test` |
| Coverage | Executed lines and branches | `make coverage` |
| Bandit | Python source security risks | `make security` |
| pip-audit | Known dependency vulnerabilities | `make audit` |

## Environment

Linux, Python 3.10+ (3.12 recommended), Git and Make. `make install` creates an independent `.venv`, upgrades pip inside it and installs the `dev` and `opcua` extras. Docker is needed for containerized scenarios, not unit tests. WSL 2 is a compatibility target, not a validated platform yet. See [development environment](development-environment.md).

Dependency versions are bounded in `pyproject.toml`. `make validate` captures installed versions in `reports/R02/constraints-local.txt`. On a compatible environment, `LAB_CONSTRAINTS=reports/R02/constraints-local.txt make install` reuses those constraints. This is not a tested cross-platform lock or proof of bit-for-bit reproducibility. Review any constraints that pin an outdated installer.

## Acceptance criteria

The historical quality recipe checks dependencies, compilation, Ruff, formatting, Mypy for configuration and logging, Pytest and a minimum test count. Coverage is measured without an arbitrary threshold. The English increments additionally run full-source Mypy, Bandit and regression/integration checks; examine nonzero results before publication. `pip-audit` uses an external vulnerability service and does not receive industrial telemetry. It does not audit the unpublished local package or all OS/image components.

`make validate` produces local reports ignored by Git. Docker, full release acceptance (`make validate-release`) and remote pipeline results are separate evidence. Historical coverage does not substitute for a fresh English measurement.
