from __future__ import annotations

from typing import Any, Dict

from app.agents.base_agent import BaseAgent
from app.agents.planner import PlannerAgent
from app.models.state import AgentState


class ManagerAgent(BaseAgent):
    name = "Manager"
    description = "Coordinates the planning workflow"
    goal = "Receive an issue and delegate to the planner"

    def __init__(self, planner_agent: PlannerAgent | None = None) -> None:
        super().__init__()
        self.planner_agent = planner_agent or PlannerAgent()

    def run(self, state: AgentState) -> AgentState:
        state.current_agent = self.name
        state.status = "planning"
        state.activity_feed.append("Manager received the issue")
        return state

    def plan_issue(self, issue: str) -> Dict[str, Any]:
        state = AgentState(issue=issue)
        state = self.run(state)
        state = self.planner_agent.run(state)
        return state.model_dump()
