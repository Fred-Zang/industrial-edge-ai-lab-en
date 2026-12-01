"""Local interactive session without OT actuation or remote transmission."""

from uuid import uuid4

from langgraph.types import Command
from langsmith import tracing_context

from industrial_edge_lab.agentic.workflow import IncidentState, compile_graph


class DiagnosticSession:
    """One isolated thread per incident; state retained in process memory."""

    def __init__(self) -> None:
        self.graph = compile_graph(interactive=True)
        if self.graph is None:
            raise RuntimeError("LangGraph required")
        self.config = {"configurable": {"thread_id": uuid4().hex}}
        self.started = False
        self.pending = False

    def start(self, incident: IncidentState) -> dict:
        """Start the local diagnosis once and track any pending interruption."""
        if self.started:
            raise RuntimeError("Session already started")
        self.started = True
        # Pass only authorized data to the graph.
        # Explicit field access enables static verification by Mypy.
        payload: IncidentState = {}
        if "incident_id" in incident:
            payload["incident_id"] = incident["incident_id"]
        if "machine_id" in incident:
            payload["machine_id"] = incident["machine_id"]
        if "events" in incident:
            payload["events"] = incident["events"]
        with tracing_context(enabled=False):
            result = self.graph.invoke(payload, self.config)
        self.pending = bool(result.get("__interrupt__"))
        return result

    def resume(self, approved: bool) -> dict:
        """Resume the same thread after a Boolean decision, without OT actuation."""
        if not self.pending or type(approved) is not bool:
            raise ValueError("No pending review or non-Boolean decision")
        with tracing_context(enabled=False):
            result = self.graph.invoke(Command(resume=approved), self.config)
        self.pending = bool(result.get("__interrupt__"))
        return result
