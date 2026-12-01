"""P08: correlation, data reduction and metrics without network dependencies."""

from __future__ import annotations

import hashlib
from collections import Counter


def event_key(event: dict) -> str:
    """Generate a stable identity from the P02 deduplication fields."""
    parts = (str(event.get(k, "")) for k in ("edge_node_id", "machine_id", "run_id", "sequence"))
    return "evt-" + hashlib.sha256("|".join(parts).encode()).hexdigest()[:16]


def summarize(nodes: list[dict], events: list[dict], outbox: dict | None = None) -> dict:
    """Leave measurements unchanged and limit the number of returned rows."""
    valid = [dict(item) for item in events[:100] if isinstance(item, dict)]
    counts = Counter(str(item.get("status", "UNKNOWN")) for item in valid)
    enriched = [{**item, "correlation_id": event_key(item)} for item in valid]
    return {
        "fleet_total": len(nodes),
        "fleet_online": sum(bool(item.get("online")) for item in nodes),
        "fleet_converged": sum(bool(item.get("converged")) for item in nodes),
        "sample_alerts": counts.get("ALERT", 0),
        "sample_size": len(valid),
        "outbox": outbox or {"total": 0, "acked": 0, "pending": 0, "attempts": 0},
        "events": enriched,
    }
