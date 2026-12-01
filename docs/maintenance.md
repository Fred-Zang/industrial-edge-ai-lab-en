# Lab maintenance guide

The lab experiments with two industrial telemetry paths, CPU ML inference and separately triggered supervised diagnostics. No physical equipment is controlled. Data is synthetic.

## Code paths

```mermaid
flowchart TD
  A[MQTT simulator] --> C[Mosquitto broker]
  B[Virtual OPC UA controller] --> G[Gateway] --> C
  C --> E[Edge subscriber] --> F[Classification and ML]
  F --> S[(SQLite)] --> H[Edge API] --> I[Dashboard]
  J[Explicit diagnostics] --> K[LangGraph] --> L[Human review]
  M[Edge agents] <--> N[Control Plane]
  O[Independent outbox] --> N
```

Diagnostics, fleet and synchronization are complementary experiments; the broker does not automatically trigger the graph or populate the outbox.

## Responsibilities and validation

| Domain | Code | Representative tests |
|---|---|---|
| Configuration and security | [common](../src/industrial_edge_lab/common/) | [test_config_contract.py](../tests/unit/test_config_contract.py), [test_http_security.py](../tests/unit/test_http_security.py), [test_logging.py](../tests/unit/test_logging.py) |
| Simulation | [simulator](../src/industrial_edge_lab/simulator/) | [test_simulator_machines.py](../tests/unit/test_simulator_machines.py) |
| Acquisition OPC UA | [opcua](../src/industrial_edge_lab/opcua/) | [test_opcua.py](../tests/unit/test_opcua.py) |
| Gateway | [gateway](../src/industrial_edge_lab/gateway/) | [test_gateway.py](../tests/unit/test_gateway.py) |
| Processing and storage | [edge](../src/industrial_edge_lab/edge/) | [test_edge_processing.py](../tests/unit/test_edge_processing.py), [test_edge_store.py](../tests/unit/test_edge_store.py), [test_edge_api.py](../tests/unit/test_edge_api.py) |
| CPU inference | [ml](../src/industrial_edge_lab/ml/) | [test_ml_model.py](../tests/unit/test_ml_model.py) |
| Diagnostics and evaluation | [agentic](../src/industrial_edge_lab/agentic/) | [test_diagnostic_session.py](../tests/unit/test_diagnostic_session.py), [test_agentic_evaluation.py](../tests/unit/test_agentic_evaluation.py), [test_observability.py](../tests/unit/test_observability.py) |
| Central management | [control_plane](../src/industrial_edge_lab/control_plane/) | [test_control_plane_api.py](../tests/unit/test_control_plane_api.py), [test_fleet_ota.py](../tests/unit/test_fleet_ota.py), [test_sync_api.py](../tests/unit/test_sync_api.py) |
| Fleet and simulated OTA | [fleet](../src/industrial_edge_lab/fleet/) | [test_fleet_agent.py](../tests/unit/test_fleet_agent.py), [test_fleet_ota.py](../tests/unit/test_fleet_ota.py) |
| Synchronization | [sync](../src/industrial_edge_lab/sync/) | [test_sync_outbox.py](../tests/unit/test_sync_outbox.py) |
| Monitoring | [dashboard](../src/industrial_edge_lab/dashboard/) | [test_dashboard.py](../tests/unit/test_dashboard.py) |

## Python interface inventory

The following inventory is regenerated from the English module and public interface docstrings in the EN02-F source snapshot. It retains source links and CLI context. Consult implementations for exact signatures and side effects; historical Pxx references describe experimental stages, not supported launcher scripts.

### [agentic/demo.py](../src/industrial_edge_lab/agentic/demo.py)

Synthetic demonstration: Edge processing followed by supervised diagnosis.

- `demo`: Run the components in memory, without a broker, cloud or PLC.
- `main`: Run the supervised demonstration or local benchmark according to the arguments.

### [agentic/evaluation_p13.py](../src/industrial_edge_lab/agentic/evaluation_p13.py)

P13: deterministic evaluation of five synthetic P06 incidents.

No OT reads, no LLM and no network transmission in local mode.
The historical scenarios and criteria are retained to measure contradiction handling.

- `cases`: Return fixed scenarios isolated from industrial data.
- `input_for`: Build the inputs accepted by the existing graph.
- `evaluate_case`: Evaluate hypothesis, decision, OT prohibition, provenance and HITL safety.
- `local_evaluation`: Evaluate the diagnostic workflow deterministically, without accessing LangSmith.
- `cloud_permission`: Require explicit consent, an API key and a dedicated synthetic-data project.
- `langsmith_evaluation`: Publish a synthetic dataset and run an experiment with deterministic evaluators. Example creation is separate from execution to avoid adding duplicates on each run. Network API access is opt-in only.
- `main`: CLI for both modes, without implicit cloud activation.

### [agentic/observability_p12.py](../src/industrial_edge_lab/agentic/observability_p12.py)

P12: controlled local traces of a real P06 LangGraph workflow.

Cloud mode is EXPLICIT and restricted to synthetic data.
This demonstration accesses neither the OPC UA PLC nor the OT network.

- `synthetic_incident`: Provide the fixed public incident, the only accepted scenario.
- `allow_langsmith`: Reject cloud access without explicit opt-in and a LangSmith API key.
- `trace_demo`: Execute real LangGraph nodes and log metadata only.
- `main`: CLI command with default output confined to untracked logs/.

### [agentic/session.py](../src/industrial_edge_lab/agentic/session.py)

Local interactive session without OT actuation or remote transmission.

- `DiagnosticSession`: One isolated thread per incident; state retained in process memory.
  - `start`: Start the local diagnosis once and track any pending interruption.
  - `resume`: Resume the same thread after a Boolean decision, without OT actuation.

### [agentic/tools.py](../src/industrial_edge_lab/agentic/tools.py)

LangChain Core contract for a telemetry tool without external access.

- `telemetry_evidence`: Select up to ten supplied events for the requested machine, in read-only mode.
- `read_telemetry_node`: The graph invokes the tool explicitly; no LLM chooses its permissions.

### [agentic/workflow.py](../src/industrial_edge_lab/agentic/workflow.py)

LangGraph: IN simulated incident, OUT evidence-based diagnosis and HITL audit.

CLI: python -m industrial_edge_lab.agentic.workflow
Dependencies: langgraph (recommended), optional sqlite3. No OT actuation.
A fallback executor traverses the same nodes deterministically.

- `IncidentState`: Inspectable and archivable graph data contract.
- `read_telemetry`: Read-only tool: at most 10 events, without network access.
- `classify`: Analyze the latest measurement without making unsupported hypotheses.
- `human_gate`: Safety gate: only the report may be approved, never machine actuation.
- `render_report`: Create a traceable diagnosis without inventing documentary sources.
- `route_after_classify`: Insufficient evidence must never be approved.
- `insufficient`: Record abstention when the evidence is inconclusive.
- `review_interrupt`: Pause the graph before explicit report approval.
- `compile_graph`: Build a real LangGraph StateGraph when available.
- `run`: Execute the typed graph and retain an engine-independent audit trail.
- `main`: Demonstrate the workflow without network or physical machine access.

### [common/archive_check.py](../src/industrial_edge_lab/common/archive_check.py)

Strict JSONL archive validation for P01 Docker tests.

IN: JSONL path, pre-start line count and validation mode.
OUT: event count (snapshot) or new event count (check).
CLI: python -m industrial_edge_lab.common.archive_check snapshot PATH
      python -m industrial_edge_lab.common.archive_check check PATH BASELINE
Dependencies: Python standard library only.
Exit codes: 0 success, 1 pending (no new event), 2 read/schema error.

- `ArchiveInvalid`: Indicate an unreadable archive or an invalid event.
- `event_count`: Validate JSON lines and count persisted events. Args: path: Persistent archive shared between Docker and the host. allow_missing: Allow a missing archive before the first start. Returns: Number of non-empty lines containing valid events. Raises: ArchiveInvalid: Unexpected missing file, I/O error or invalid JSON.
- `main`: Provide a deterministic CLI for the Bash test script.

### [common/config.py](../src/industrial_edge_lab/common/config.py)

Read local configuration shared by VS Code, Spyder and services.

IN: optional .env path and process environment variables.
OUT: immutable LabConfig dataclass with absolute paths and validated values.
CLI: python -m industrial_edge_lab.common.config
Dependencies: Python 3.10+ standard library; no API or network connection.
Effects: no writes; print non-secret configuration when invoked as a CLI.

Explicit loading avoids dependence on Spyder's working directory.
When a key is defined in both places, the process environment variable
takes precedence over the .env file value.

- `read_dotenv`: Read KEY=VALUE lines without executing code or modifying the environment. Args: path: Path to the optional .env file. Returns: Dictionary of stripped strings, without printing sensitive values. Raises: ValueError: If a non-empty line does not have the KEY=VALUE form.
- `resolve_directory`: Resolve an absolute or relative directory from the repository root.
- `LabConfig`: Validated configuration independent of the current working directory.
- `load_config`: Combine .env and environment settings, then validate the P00 values. Args: env_file: Alternative file for tests and Spyder. Returns: Immutable LabConfig instance. Raises: ValueError: If the node count or log level is invalid.

### [common/http.py](../src/industrial_edge_lab/common/http.py)

Lab HTTP transport with explicit schemes and no redirects.

- `NoRedirect`: Never forward headers or data to a redirect target.
  - `redirect_request`: Reject redirects to avoid forwarding the request to another URL.
- `open_http`: Reject local protocols and URLs containing credentials.

### [common/logging_setup.py](../src/industrial_edge_lab/common/logging_setup.py)

Configure console logging and rotating JSONL event archives.

IN: component name, LabConfig, optional correlation ID.
OUT: Python logger writing to stdout and logs/<component>.jsonl.
CLI: python -m industrial_edge_lab.common.logging_setup
Dependencies: standard library and local LabConfig.
Effects: create logs/ and write a demo event when invoked directly.

Never include secrets or real industrial payloads in log messages.

- `JsonLineFormatter`: Render each event as a JSON object for external tools.
  - `format`: Serialize the log record and correlation ID as JSON.
- `configure_logging`: Create two handlers without duplicates across repeated Spyder runs. Args: component: Stable identifier used as the log filename. config: Optional configuration; defaults to loading the local .env file. Returns: Logger with console output and a 1 MiB JSONL archive, with 3 backups. Raises: ValueError: If the component name is unsafe for a path.

### [common/measurements.py](../src/industrial_edge_lab/common/measurements.py)

Compute a deterministic thermal measurement for initial tests and Spyder.

IN: machine ID, temperature in degrees Celsius, optional threshold.
OUT: inspectable dictionary (machine, temperature, threshold, anomaly, status).
CLI: python -m industrial_edge_lab.common.measurements
Dependencies: standard library; no sensor or model required.
Effects: none, except printing the result when invoked directly.

- `analyze_temperature`: Classify a sample using a test rule rather than an AI model. Args: machine_id: Non-empty ID of a simulated machine. temperature_c: Finite temperature in degrees Celsius. threshold_c: Finite strict trigger threshold. Returns: Deterministic diagnostic dictionary for inspection in Spyder. Raises: ValueError: Empty ID or non-finite temperature/threshold.

### [control_plane/api.py](../src/industrial_edge_lab/control_plane/api.py)

Local HTTP API for the P03 control plane.

CLI: uvicorn industrial_edge_lab.control_plane.api:app --host 127.0.0.1 --port 8003
Dependencies: FastAPI, sqlite3. IN: REST JSON configuration and heartbeats.
OUT: JSON inventory, versions and audit events. No real deployment in P03.
IMPORTANT: no general authentication; host port is bound to 127.0.0.1 only.

- `RegisterRequest`: Initial registration of simulated hardware.
- `HeartbeatRequest`: Observed state reported by an Edge agent.
- `DesiredRequest`: Declaration of desired state without executing a binary.
- `database`: Create a connection per request and always close it.
- `safely`: Convert domain errors into explicit HTTP errors.
- `health_check`: Expose HTTP health and verify SQLite access.
- `nodes`: List nodes and convergence toward their desired state.
- `node`: Return the observed state of a simulated Edge device.
- `node_register`: Register a simulated device idempotently.
- `node_heartbeat`: Accept a monotonic heartbeat and update the observed version.
- `node_desired`: Change only the desired state, not actual industrial software.
- `audit`: List configuration changes recorded through the API.
- `ReleaseRequest`: Demo release: a JSON artifact, not an executable program.
- `RolloutRequest`: Ordered nodes: first is the canary, the others form the second wave.
- `DeploymentReport`: Report from an agent after integrity and health checks.
- `api_release`: Publish an immutable demo release artifact (JSON only).
- `api_get_release`: Expose versioned content with its SHA-256 checksum.
- `api_start_rollout`: Initially target only the canary; other nodes wait.
- `api_get_rollout`: Expose rollout stages and individual node statuses.
- `api_advance_rollout`: Allow the general wave after confirmed canary success.
- `api_finish_rollout`: Mark completed only after confirmation from every node.
- `api_deployment_report`: Record healthy or rolled_back and stop a failed campaign.
- `SyncRequest`: Bounded JSON event for the central inbox.
- `verify_sync_token`: Reject calls without the demo token without logging its value.
- `sync_events`: Return a stable ACK, including on retries.
- `sync_events_list`: Expose received identifiers to verify recovery.

### [control_plane/deployments.py](../src/industrial_edge_lab/control_plane/deployments.py)

P04 simulated release management, canary waves and deployment states.

CLI: imported by the FastAPI API; no remote binary execution.
Dependencies: sqlite3, hashlib and json from the standard library.
IN: versions, nodes and health reports. OUT: immutable manifests, rollout states and SQLite audit logs.

- `initialize`: Create P04 tables in an existing P03 registry without deleting data.
- `timestamp`: Return an ISO UTC timestamp for release creation records.
- `canonical`: Serialize data in a stable order for SHA-256 digests.
- `publish`: Publish an immutable release containing simulated JSON data only.
- `get_release`: Return a verifiable manifest and JSON artifact.
- `start_rollout`: Schedule a canary on the first node and a second wave on the others.
- `get_rollout`: Expose each node's results and the active deployment stage.
- `report`: Store installation results; a failure stops the relevant rollout.
- `advance`: Open the next wave only after the canary is reported healthy.
- `finish`: Finish the rollout only when every node is healthy.

### [control_plane/registry.py](../src/industrial_edge_lab/control_plane/registry.py)

Durable SQLite registry for the simulated Edge fleet.

CLI: python -m industrial_edge_lab.control_plane.registry --db data/fleet.sqlite
Dependencies: Python standard library. IN: identifiers, versions and JSON heartbeats.
OUT: inventory, desired and actual state, audit log and freshness status.
P03 reconciliation simulates configuration changes, never an OTA update.

- `utc_now`: Return an ISO 8601 UTC timestamp with explicit timezone.
- `validate_node`: Validate a stable node identifier supplied by the agent.
- `validate_version`: Reject unreadable or excessively long version strings.
- `connect`: Initialize local storage with WAL for concurrent reads.
- `register`: Register a node idempotently without resetting its desired state.
- `get_node`: Return node state and calculate heartbeat freshness.
- `list_nodes`: List registered nodes and their derived indicators.
- `set_desired`: Declare a target version without changing the running version.
- `heartbeat`: Update observed state and prevent sequence numbers from decreasing.
- `audit_events`: Display recent decisions without exposing secrets.
- `main`: Display the inventory through the CLI without starting an HTTP server.

### [dashboard/aggregate.py](../src/industrial_edge_lab/dashboard/aggregate.py)

P08: correlation, data reduction and metrics without network dependencies.

- `event_key`: Generate a stable identity from the P02 deduplication fields.
- `summarize`: Leave measurements unchanged and limit the number of returned rows.

### [dashboard/app.py](../src/industrial_edge_lab/dashboard/app.py)

P08 read-only dashboard: three independent sources and explicit degraded state.

CLI: uvicorn industrial_edge_lab.dashboard.app:app --host 0.0.0.0 --port 8000
No OT command routes or access to synchronization tokens.

- `remote_json`: Query a local API with a timeout, without transmitting sensitive data.
- `local_backlog`: Read the existing outbox in strictly read-only SQLite mode.
- `snapshot`: Fault isolation: the dashboard remains available if a central API stops.
- `health`: Dashboard liveness is independent of control plane availability.
- `ready`: Report degraded sources explicitly without preventing display.
- `api_snapshot`: Return a view without secrets or state changes.
- `home`: Static interface with safe DOM insertion through textContent.

### [edge/api.py](../src/industrial_edge_lab/edge/api.py)

Read-only query API for the Edge node.

IN: SQLite database /app/data/edge-events.sqlite populated through MQTT.
OUT: GET /health, GET /stats, GET /events?limit=10 (HTTP JSON).
CLI: python -m uvicorn industrial_edge_lab.edge.api:app --host 0.0.0.0 --port 8000
Dependencies: fastapi, uvicorn and edge.store.
Endpoints do not control PLCs or modify measurements.

- `database_path`: Resolve the SQLite file, configurable for tests and Docker.
- `health`: Check local SQLite access: 200 if available, otherwise 503.
- `stats`: Expose local counters even without an MQTT broker connection.
- `events`: Return the latest locally stored events.

### [edge/processing.py](../src/industrial_edge_lab/edge/processing.py)

Validate and classify telemetry messages received by an Edge runtime.

IN: JSON payload with schema_version, machine_id, sequence and measurements.
OUT: event enriched with anomaly, reasons and status.
CLI: python -m industrial_edge_lab.edge.processing
Dependencies: standard library only; no broker connection.

- `classify_message`: Validate the structure and detect local threshold violations. Args: payload: Industrial measurement following the P01 telemetry schema. Returns: Copy of the measurement with anomaly, reasons and status fields. Raises: ValueError: Invalid schema, non-finite data or negative sequence.

### [edge/store.py](../src/industrial_edge_lab/edge/store.py)

Local SQLite persistence for an Edge node that can operate offline.

IN: classified event dict (schema_version, machine_id, sequence, status).
OUT: inserted event or ignored duplicate; queryable counters and history.
CLI: python -m industrial_edge_lab.edge.store --db data/p02-demo.sqlite --stats
Dependencies: sqlite3, json and pathlib (standard library).
SQLite is self-contained and persists in the Edge /app/data volume.

- `open_store`: Open the database, create the schema and configure WAL concurrency. Args: db_path: Path to the SQLite file on disk. Returns: SQLite connection to be closed by the caller.
- `insert_event`: Store a measurement atomically; return False for a duplicate (QoS 1). Args: connection: Initialized SQLite database connection. event: Event enriched by the Edge classifier. Returns: True for a new event, False for a duplicate. Raises: KeyError, ValueError, sqlite3.Error: Invalid event or I/O failure.
- `counts`: Return counts of persisted measurements and anomalies.
- `last_events`: Load the latest events, ordered from newest to oldest.
- `main`: Print database statistics for node diagnostics.

### [edge/subscriber.py](../src/industrial_edge_lab/edge/subscriber.py)

Subscribe to MQTT measurements and archive diagnostics locally.

IN: MQTT broker, JSON messages on industrial/v1/+/telemetry, EDGE_NODE_ID.
OUT: Edge JSONL logs, data/edge-events-en.jsonl and data/edge-events-en.sqlite.
CLI: python -m industrial_edge_lab.edge.subscriber
Dependencies: paho-mqtt>=2.1 and processing.py for classification.
Policy: no industrial PLC control; read-only operation.

- `append_event`: Archive an event as one UTF-8 JSON line and flush immediately.
- `run`: Subscribe to the industrial topic and persist each valid message.

### [fleet/agent.py](../src/industrial_edge_lab/fleet/agent.py)

Simulated Edge reconciliation agent using local outbound HTTPS/HTTP.

CLI: python -m industrial_edge_lab.fleet.agent
Dependencies: urllib and json from the standard library.
IN: FLEET_URL, EDGE_NODE_ID, AGENT_STATE_FILE.
OUT: control plane heartbeats, durable JSON state and stdout logs.
P04 verifies and installs JSON manifests only; no binary is executed.

- `request_json`: Exchange JSON with the central API using a network timeout.
- `load_state`: Load durable local state or initialize a symbolic version.
- `save_state`: Save state atomically to withstand restarts.
- `reconcile_step`: Run one cycle: registration, heartbeat, comparison and simulation. Args: base: Network URL of the control plane. node_id: Stable identifier of the simulated Edge device. state: Mutable node state with sequence and actual_version. auto_apply: Enables SYMBOLIC reconciliation only. transport: Injectable HTTP client for tests and Spyder. Returns: Enriched state containing the latest reconciliation decision.
- `main`: Run a simulated agent continuously without destructive host commands.

### [fleet/ota.py](../src/industrial_edge_lab/fleet/ota.py)

Simulated OTA installation and SHA-256 verification with atomic rollback.

CLI: imported by fleet.agent; demonstration through Makefile commands.
Dependencies: standard library only. IN: HTTP JSON manifest, local state, release path.
OUT: atomic local JSON release, healthy/rolled_back decision and caller logs.
No binary download or execution and no Docker access: controlled simulation.

- `install_release`: Verify the digest and health check before replacing the active artifact. Verification precedes replacement: a rejected release leaves the previous version and installed file unchanged. Renaming replaces the JSON file atomically. IN: release with payload/sha256, writable path, current version. OUT: {status,actual_version,reason}. Failure does not raise a domain exception.

### [gateway/bridge.py](../src/industrial_edge_lab/gateway/bridge.py)

P10 OPC UA acquisition followed by MQTT transport using the P01 schema.

No OPC UA writes, machine commands or access to real OT equipment.
Quality, value and freshness errors prevent publication.

- `normalize`: Convert an OPC UA reading into validated P01 telemetry. `sequence` and `run_id` identify the gateway publication, while `opcua_sequence` records the generation of the simulated source.
- `collect`: Read all three machines without writing; reject incomplete cycles.
- `run`: Publish snapshots to Mosquitto with QoS 1 and network reconnection.
- `main`: Start the gateway with explicit network parameters.

### [ml/model.py](../src/industrial_edge_lab/ml/model.py)

Lightweight local ML: synthetic sensor inputs, SHA-256 JSON model and metrics.

CLI: python -m industrial_edge_lab.ml.model train data/ml/model.json
CLI: python -m industrial_edge_lab.ml.model predict data/ml/model.json 88 3.1
Dependencies: standard library. No code deserialization (pickle prohibited).

- `samples`: Generate a fixed-seed dataset labeled by a simulation oracle.
- `split`: Split by stable ID to prevent overlap between training and test sets.
- `infer`: Apply a serialized model after checking that inputs are finite numbers.
- `validate`: Reject unexpected schema, types, versions and features.
- `score`: Measure precision and recall using TP, TN, FP and FN counts.
- `train`: Learn two thresholds by grid search without inspecting the test set.
- `save`: Atomically write a JSON envelope containing the model SHA-256 digest.
- `load`: Verify the digest before returning the model (no executable code).
- `predict_or_fallback`: Fall back to P01 rules if no validated model is available.
- `main`: CLI entry point returning an exit code to the parent shell.

### [opcua/client.py](../src/industrial_edge_lab/opcua/client.py)

P10 read-only OPC UA client: read tags from a simulated PLC.

- `read_snapshot`: Read all variables by BrowseName without writing to the OPC UA address space.
- `main`: Read and display a snapshot of the simulated OPC UA machine.

### [opcua/model.py](../src/industrial_edge_lab/opcua/model.py)

Deterministic virtual machine model; no real OT connection.

The simulation intentionally separates data generation from OPC UA transport.

- `MachineSnapshot`: Immutable snapshot of machine measurements and simulated quality.
- `snapshot`: Return a reproducible measurement; the timestamp does not affect calculations.

### [opcua/server.py](../src/industrial_edge_lab/opcua/server.py)

Demonstration OPC UA server with no actuator commands or client writes.

CLI: python -m industrial_edge_lab.opcua.server --host 127.0.0.1 --port 4840
Values are generated in memory and do not come from any physical PLC.

- `initial_values`: Isolate the domain-to-OPC UA mapping to simplify type validation.
- `serve`: Expose read-only machines; only the server loop updates tags.
- `main`: Validate parameters before opening the OPC UA port.

### [simulator/machines.py](../src/industrial_edge_lab/simulator/machines.py)

Generate synthetic industrial measurements and reproducible anomalies.

IN: machine ID, measurement index, normal|overheat|vibration scenario.
OUT: JSON-serializable dict with UTC timestamp, temperature and vibration.
CLI: python -m industrial_edge_lab.simulator.machines
Dependencies: standard library; no broker required.
Conventions: no real industrial measurements; deterministic algorithm for tests.

- `generate_measurement`: Create a stable measurement for exact scenario replay. Args: machine_id: Non-empty ID of the simulated equipment. index: Non-negative measurement index. fault: Fault scenario to inject. Returns: Structured measurement with temperatures in degrees Celsius. Raises: ValueError: If a parameter is outside its allowed domain.

### [simulator/publisher.py](../src/industrial_edge_lab/simulator/publisher.py)

Publish synthetic measurements over MQTT with reconnection support.

IN: MQTT_HOST, MQTT_PORT, SIM_MACHINE_IDS, SIM_FAULT_MODE, SIM_INTERVAL_SECONDS.
OUT: MQTT QoS 1 messages on industrial/v1/<machine_id>/telemetry and JSONL logs.
CLI: python -m industrial_edge_lab.simulator.publisher
Dependencies: paho-mqtt>=2.1 and industrial_edge_lab.
Shutdown: Ctrl+C or Docker signal; the parent shell remains open.

- `run`: Start an MQTT publisher and publish sensor data until shutdown is requested.

### [sync/inbox.py](../src/industrial_edge_lab/sync/inbox.py)

P07 control plane inbox: JSON event_id input, deduplicated SQLite output.

CLI: imported by FastAPI endpoints. Dependency: standard library sqlite3 only.

- `ensure`: Add the inbox without resetting the P03 inventory.
- `ingest`: INSERT OR IGNORE protects against retries and lost HTTP responses.
- `ids`: List unique identifiers stored centrally.

### [sync/outbox.py](../src/industrial_edge_lab/sync/outbox.py)

P07 outbox: JSON incident input, durable SQLite storage and acknowledgements.

CLI: python -m industrial_edge_lab.sync.outbox seed PATH NODE_ID PREFIX
Dependencies: sqlite3 and the standard library; independent of Docker.
Idempotency is based on event_id.

- `connect`: Enable WAL and lock timeouts for concurrent agents.
- `validate`: Check message size and allowed identifier characters.
- `enqueue`: Write the task transactionally without deleting an existing event.
- `pending`: Return pending messages in stable creation order.
- `attempted`: Count the attempt even when the network is unavailable.
- `acknowledge`: Mark the event sent only after explicit central confirmation.
- `stats`: Count messages without losing already acknowledged events.
- `main`: Seed unique test events without overwriting the existing database.

### [sync/worker.py](../src/industrial_edge_lab/sync/worker.py)

P07 worker: SQLite outbox to HTTP control plane, with bounded retry backoff.

CLI: python -m industrial_edge_lab.sync.worker
IN: SYNC_DB_FILE, FLEET_URL, SYNC_SHARED_TOKEN; OUT: SQLite acknowledgements and console logs.
The worker never reads Docker.sock or executes remote commands.

- `send_one`: An event keeps the same event_id across retries.
- `flush_once`: Count attempts and acknowledge only after valid confirmation.
- `main`: Run a loop with capped backoff that can restart without losing information.

## Change without regressions

- Read the data contract and historical ADRs before changing a flow. Historical paths may be obsolete.
- Add behavior-focused tests; document inputs, outputs, exceptions and side effects of new interfaces.
- Run `make lint`, `make format-check`, `make types-all`, `make test` and `make benchmark`. For network or Docker changes, run `make validate-release`.
- Coverage does not equal quality: service loops need additional integration and failure tests.
- Keep reports, credentials and runtime data outside Git. Never enable remote tracing without explicit consent.
- Use the Makefile rather than historical Pxx launchers. Preserve the French baseline and do not mix the English runtime data with old databases.
