# Functional architecture

Two alternative industrial sources share the same Edge processing: direct MQTT simulation or a virtual OPC UA controller, translated to MQTT by a gateway. The broker decouples publishers and subscribers.

```mermaid
flowchart TD
  PLC[Virtual controller] --> GW[OPC UA to MQTT gateway]
  SIM[MQTT simulator] --> MQTT[MQTT broker]
  GW --> MQTT --> EDGE[Validation, rules and CPU ML inference]
  EDGE --> DB[(SQLite)] --> API[REST API] --> DASH[Dashboard]
  subgraph Local Edge platform
    CP[Control Plane] <--> F[3 virtual Edge agents]
    F --> O[Simulated OTA and rollback]
    OUT[Outbox] --> S[Deferred synchronization]
    S --> CP
  end
  CP --> DASH
  subgraph Separate in-memory diagnostics
    D[Edge classification] --> A[Supervised LangGraph]
    A --> E[Local benchmark]
  end
```

`make diagnostic-demo` connects Edge classification and diagnostics in a separate experiment: the graph is not automatically subscribed to MQTT and uses no generative LLM. Human control is a real interruption with a simulated decision. Synchronization and fleet management are local; no remote cloud is required. The outbox uses independently seeded events.

The synthetic ML model is used in both Docker acquisition scenarios. The dashboard is accessible on loopback. Communication interfaces, data contracts and responsibilities are documented in the code. See [deployment](deployment.md), [diagnostics](agentic-ai.md), [data contract](data-contract.md) and [portal](portal.md).
