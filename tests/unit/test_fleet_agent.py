"""Simulated reconciliation tests without a server, Docker or external network."""

from industrial_edge_lab.fleet.agent import reconcile_step


def test_symbolic_reconciliation():
    """The agent converges via a symbolic version and returns inspectable state."""
    calls = []

    def fake_transport(base, path, method="GET", payload=None):
        calls.append((method, path, payload))
        if path.endswith("heartbeat"):
            return {"desired_version": "v0.3.1"}
        return {"node_id": "EDGE-002"}

    state = reconcile_step(
        "http://fake",
        "EDGE-002",
        {"sequence": 0, "actual_version": "v0.2.0"},
        transport=fake_transport,
    )
    assert state["actual_version"] == "v0.3.1"
    assert state["sequence"] == 2
    assert state["decision"] == "simulated_apply"
    assert len(calls) == 3


def test_pending_without_autoapply():
    """Disabling reconciliation never changes the reported software version."""

    def fake_transport(base, path, method="GET", payload=None):
        return {"desired_version": "v9"}

    state = reconcile_step(
        "http://fake",
        "EDGE-002",
        {"sequence": 0, "actual_version": "v1"},
        auto_apply=False,
        transport=fake_transport,
    )
    assert state["decision"] == "pending"
    assert state["actual_version"] == "v1"
