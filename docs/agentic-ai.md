# Supervised diagnostics and evaluation

The lab explores a conditional graph with deterministic rules and a read-only LangChain Core tool. No LLM or OT command is used.

```mermaid
flowchart TD
  A[Synthetic measurement] --> B[Edge classification]
  B --> C[LangChain Core read-only tool]
  C --> D{Usable and consistent evidence?}
  D -->|No| E[Abstention]
  D -->|Yes| F[LangGraph interruption]
  F --> G[Explicit human decision]
  G --> H[Report only]
  E --> H
```

`make diagnostic-demo` combines Edge classification and in-memory diagnostics with simulated refusal. `make benchmark` reruns the five historical scenario contracts using LangGraph. `make validate-agentic` runs the acceptance checks. Interactive sessions use an isolated in-memory checkpointer and do not survive process restarts. The historical non-interactive path retains a simulated boolean; it is not access control.

Measurements on opposite sides of a threshold are treated as inconsistent within the synthetic window, where usable chronology is absent. A real operating transition may be legitimate: industrial systems must consider timestamps, measurement quality and context. The diagnostic vibration threshold (4 mm/s) differs from the historical Edge threshold (7 mm/s); harmonization requires investigation, not a claim of industrial calibration.

Remote LangSmith is explicitly optional. `industrial_edge_lab.agentic.evaluation_p13` retains its consent requirements and uses the separate English dataset `edge-ai-lab-p13-diagnostics-en-synthetic-v1`. Local validation requires no remote calls. The EN02-F benchmark passed 5/5; it does not prove that a cloud trace was received. Real operator identity, durable persistence, optional LLM integration and automatic MQTT integration remain research topics.
