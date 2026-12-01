# English data contract

The English edition intentionally changes three output literals from the historical
French edition. It is an independent experimental lab, not a drop-in replacement
for existing stored data or external consumers.

| Field | Historical value | English value |
| --- | --- | --- |
| `status` / `edge_status` | `ALERTE` | `ALERT` |
| `action_ot` | `INTERDITE` | `PROHIBITED` |
| `model` (when no model is available) | `aucun` | `none` |

`NORMAL`, raw MQTT telemetry schema version 1, topics, keys, numeric thresholds,
diagnostic decisions and the prohibition on OT actuation are unchanged.

The standard Compose launch uses `data/runtime-en/` instead of `data/runtime/`.
Standalone Edge defaults use `data/edge-events-en.sqlite` and
`data/edge-events-en.jsonl`. Existing databases and archives are not migrated or
deleted. Explicit environment overrides must point to a compatible new database
and archive; existing `.env` files are not overwritten by bootstrap.

Opening a database with the known historical status constraint fails before
changing its schema or journal mode. The English archive validator rejects
legacy status values. Keep historical artifacts for reference and do not mix
outputs from the two contracts. Stop running services before switching editions;
the editions still use the same host ports.

The optional LangSmith dataset has a separate English name. Remote evaluation
is not part of local validation. All data remains synthetic and no industrial
actuation is enabled.
