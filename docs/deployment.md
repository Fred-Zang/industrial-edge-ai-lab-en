# Local deployment and delivery

`make up` starts synthetic MQTT; `make up-opcua` selects OPC UA. Both use the same Edge chain, SQLite, APIs, fleet and dashboard. `make down` stops the English project's profiles. Persistent volumes are under `data/runtime-en/` by default. Existing legacy data is not migrated. See [data contract](data-contract.md).

Loopback services: MQTT 1883, OPC UA 4840 (OPC UA profile), Edge API 8002, Control Plane 8003 and dashboard 8008. Anonymous MQTT and demonstration tokens are unsuitable for production. No Docker socket access or OT commands are exposed by the lab. Stop other services using these ports before switching editions.

`make validate-delivery` runs two Docker acceptance scenarios using fresh data and isolated project names. Checks cover event provenance, three machines, an anomaly, three agents and the dashboard. Logs are retained and validation containers are stopped. Unit tests cover simulated OTA rollback; no real binary is deployed.

GitHub Actions is configured to run delivery checks on pushes and pull requests. GHCR publication, Trivy scanning and real application CD require separate validation. Historical launchers are not public commands; use the Makefile.

The shared Python image is built once per launch (`docker compose build edge`), then services start with `up --no-build`. This avoids concurrent image exports to the same tag. The English Compose project and image use `industrial-edge-ai-lab-en` and `industrial-edge-ai-lab-en:local`.
