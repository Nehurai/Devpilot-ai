from __future__ import annotations

from typing import Any, Dict

from langgraph.graph import END, StateGraph

from app.agents.manager import ManagerAgent
from app.agents.planner import PlannerAgent
from app.models.state import AgentState


class PlanningWorkflow:
    def __init__(self) -> None:
        self.manager = ManagerAgent()
        self.planner = PlannerAgent()
        self.graph = self._build_graph()

    def _build_graph(self) -> Any:
        workflow = StateGraph(AgentState)
        workflow.add_node("manager", self.manager.run)
        workflow.add_node("planner", self.planner.run)
        workflow.set_entry_point("manager")
        workflow.add_edge("manager", "planner")
        workflow.add_edge("planner", END)
        return workflow.compile()

    def run(self, issue: str) -> Dict[str, Any]:
        initial_state = AgentState(issue=issue)
        result = self.graph.invoke(initial_state)
        state_payload = result.model_dump() if hasattr(result, "model_dump") else result
        state_payload["current_agent"] = "Manager"
        state_payload["next_agent"] = "BackendEngineer"
        return state_payload
