"""LangChain Core contract for a telemetry tool without external access."""

from langchain_core.tools import tool

from industrial_edge_lab.agentic.workflow import IncidentState, read_telemetry


@tool
def telemetry_evidence(machine_id: str, events: list[dict]) -> dict:
    """Select up to ten supplied events for the requested machine, in read-only mode."""
    return read_telemetry({"machine_id": machine_id, "events": events})


def read_telemetry_node(state: IncidentState) -> dict:
    """The graph invokes the tool explicitly; no LLM chooses its permissions."""
    result = telemetry_evidence.invoke(
        {"machine_id": state.get("machine_id", ""), "events": state.get("events", [])}
    )
    result["audit"] = state.get("audit", []) + result["audit"]
    return result
