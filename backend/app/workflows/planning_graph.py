from __future__ import annotations

from typing import Any, Dict

from langgraph.graph import END, StateGraph

from app.agents.backend_engineer import BackendEngineerAgent
from app.agents.manager import ManagerAgent
from app.agents.planner import PlannerAgent
from app.models.context import AgentContext
from app.models.state import AgentState
from app.models.task import Task


class PlanningWorkflow:
    def __init__(
        self,
        planner_agent: PlannerAgent | None = None,
        backend_engineer_agent: BackendEngineerAgent | None = None,
    ) -> None:
        self.manager = ManagerAgent(planner_agent=planner_agent, backend_engineer_agent=backend_engineer_agent)
        self.graph = self._build_graph()

    def _build_graph(self) -> Any:
        workflow = StateGraph(AgentState)
        workflow.add_node("manager", self._run_manager)
        workflow.set_entry_point("manager")
        workflow.add_edge("manager", END)
        return workflow.compile()

    def _run_manager(self, state: AgentState) -> AgentState:
        return self.manager.start_project(state.issue)

    def run(self, issue: str) -> Dict[str, Any]:
        initial_state = AgentState(issue=issue)
        result = self.graph.invoke(initial_state)
        state_payload = result.model_dump() if hasattr(result, "model_dump") else result
        return state_payload

    def generate_file(self, *, issue: str, task: Task, context: AgentContext | None = None) -> Dict[str, Any]:
        return self.manager.generate_backend_file(issue=issue, task=task, context=context).model_dump()
