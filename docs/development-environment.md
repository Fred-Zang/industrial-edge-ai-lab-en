# Development environment: Linux and Windows WSL 2

## Scope and evidence

Native Linux amd64 with Python 3.12.3, Docker Engine 29.2.1 and Docker Compose 5.0.2 passed EN05 final acceptance. WSL 2 is a compatibility target, not a tested platform for this edition. The same Bash, Python, Git, Make and Linux container workflow is intended for both. No Windows-native Python environment or PowerShell port of the Makefile is required. The actual Windows distribution, Docker setup and security policy must be confirmed by the operator.

## Native Linux

Use a supported Linux distribution. Install Git, Make, Python 3.12 and its venv support using the distribution's approved package sources. For example, on Ubuntu 24.04, if allowed:

```bash
sudo apt update
sudo apt install git make python3 python3-venv
```

Use an approved Docker Engine installation with the modern Compose plugin (`docker compose`) for integration. Docker access is privileged; follow the organization's policy rather than making sockets world-writable or disabling protections. The unit tests do not require Docker.

## Windows with WSL 2

An administrator-approved WSL 2 distribution (for example Ubuntu 24.04) is required. These two diagnostic commands are for **Windows PowerShell**, not Linux Bash:

```powershell
wsl --status
wsl --list --verbose
```

Confirm the selected distribution reports version 2. Run all subsequent lab commands inside its Linux terminal. Keep the checkout and `.venv` under the Linux home directory, not `/mnt/c/Users/...`, to preserve Linux file permissions and avoid filesystem performance problems. Install the same Linux prerequisites as above. With VS Code, use the WSL extension and open the project from the Linux terminal (`code .`); select `.venv/bin/python` as interpreter. Do not reuse a Windows virtual environment.

For Docker Desktop, use the WSL 2 backend, Linux containers and enable WSL integration for the chosen distribution. Alternatively, where approved, use Docker Engine and the modern Compose plugin within the Linux distribution. Use one configured engine, not competing installations; confirm the active context and that bind mounts refer to the Linux filesystem. Do not assume Docker Desktop is licensed or permitted in an enterprise environment. No privileged container or Docker socket mount is required by the lab.

Official references:

- https://learn.microsoft.com/en-us/windows/wsl/setup/environment
- https://docs.docker.com/desktop/features/wsl/
- https://docs.docker.com/desktop/features/wsl/best-practices/

## Shared installation and checks (Linux Bash)

From the English repository root:

```bash
python3 --version
make doctor
make install
.venv/bin/python -m pip check
make lint
make format-check
make types-all
make test
make benchmark
make diagnostic-demo
make validate-agentic
make security
make audit
make portal
```

`pyproject.toml` is the dependency source of truth. Bootstrap upgrades pip in `.venv` and installs the project with the `dev` and `opcua` extras. Existing `.env` is not overwritten. Use `LAB_CONSTRAINTS` only with a reviewed compatible constraints file. Internet access is needed for dependency installation and vulnerability auditing. Corporate proxies, private mirrors and certificates must be configured through approved mechanisms; do not disable certificate checks or commit secrets.

## Docker and browser checks

```bash
docker context show
docker version
docker compose version
make validate-delivery
```

The delivery recipe exercises MQTT and OPC UA separately and checks cleanup. It requires free ports 1883, 4840, 8002, 8003 and 8008. Run only one edition/profile at a time. Ordinary English runtime data lives under `data/runtime-en/`; do not move old SQLite databases into it. If files are owned by a different user, resolve ownership under the organization's policy, not by using recursive world-writable permissions.

For manual checks, run `make up`, `make demo`, then open `http://127.0.0.1:8008/`, `http://127.0.0.1:8002/docs` and `http://127.0.0.1:8003/docs` in the browser. Run `make down` afterwards; repeat with `make up-opcua`. On WSL 2 also check access from the Windows browser; localhost forwarding depends on the network configuration and firewall. Never expose anonymous demonstration MQTT or APIs to a shared network to fix access problems.

Use `make serve` for the static portal at `http://127.0.0.1:8080/`; stop it with Ctrl+C. Only the portal directory is served.

## Platform acceptance matrix

| Evidence | Native Linux | GitHub Ubuntu runner (English edition) | WSL 2 |
|---|---|---|---|
| Installation and software quality | Passed | Passed at initial English public commit | Pending |
| Agentic checks and benchmark | Passed | Local benchmark and tests passed in CI; full dedicated recipe not run | Pending |
| MQTT and OPC UA delivery checks | Passed | Passed at initial English public commit | Pending |
| Final English release and coverage | Passed at EN05 and EN06-B | Full release recipe not run in CI | Pending |
| Windows browser and Linux bind mounts | Not applicable | Not applicable | Pending |

A successful Ubuntu CI job is not WSL 2 evidence. To qualify WSL 2, record the Windows/WSL versions, distribution, CPU architecture, Python and Docker versions and the exact Git commit, then repeat installation, all acceptance checks and manual browser access. Keep logs private and publish only reviewed aggregate results. A third-party or remote WSL 2 workstation can perform this qualification; native Linux development can continue independently.
