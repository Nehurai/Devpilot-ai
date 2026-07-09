from __future__ import annotations

from datetime import datetime, timezone
from time import perf_counter
from typing import Any

from app.agents.backend_engineer import BackendEngineerAgent
from app.agents.base_agent import BaseAgent
from app.agents.planner import PlannerAgent
from app.models.context import AgentContext
from app.models.state import AgentState, TimelineEvent
from app.models.task import Task


class ManagerAgent(BaseAgent):
    def __init__(
        self,
        planner_agent: PlannerAgent | None = None,
        backend_engineer_agent: BackendEngineerAgent | None = None,
    ) -> None:
        super().__init__(name="Manager", description="Coordinates the planning workflow")
        self.planner_agent = planner_agent or PlannerAgent()
        self.backend_engineer_agent = backend_engineer_agent or BackendEngineerAgent()

    def _log(self, state: AgentState, message: str) -> None:
        state.logs.append(f"[Manager] {message}")

    def _record_timeline_event(
        self,
        state: AgentState,
        *,
        agent: str,
        status: str,
        started_at: datetime,
        duration_ms: int,
    ) -> None:
        state.timeline.append(
            TimelineEvent(
                agent=agent,
                status=status,
                started_at=started_at.isoformat(),
                ended_at=datetime.now(timezone.utc).isoformat(),
                duration_ms=duration_ms,
            )
        )

    def run(self, state: AgentState) -> AgentState:
        state.current_agent = self.name
        state.status = "planning"
        state.next_agent = "Planner"
        self._log(state, "Received Issue...")
        self._log(state, "Created AgentState...")
        self._log(state, "Delegating to Planner...")
        return state

    def start_project(self, issue: str) -> AgentState:
        state = AgentState(issue=issue)
        manager_started_at = datetime.now(timezone.utc)
        manager_timer = perf_counter()
        state = self.run(state)

        planner_started_at = datetime.now(timezone.utc)
        planner_timer = perf_counter()
        state.tasks = self.planner_agent.plan(issue, logs=state.logs)
        self._record_timeline_event(
            state,
            agent="Planner",
            status="completed",
            started_at=planner_started_at,
            duration_ms=round((perf_counter() - planner_timer) * 1000),
        )

        state.status = "planned"
        state.current_agent = self.name
        state.next_agent = self._decide_next_agent(state)
        self._log(state, f"Received {len(state.tasks)} Tasks...")
        self._log(state, f"Next Agent: {state.next_agent}")
        self._record_timeline_event(
            state,
            agent=self.name,
            status="completed",
            started_at=manager_started_at,
            duration_ms=round((perf_counter() - manager_timer) * 1000),
        )
        return state

    def _decide_next_agent(self, state: AgentState) -> str:
        for task in state.tasks:
            if task.owner == "BackendEngineer":
                return "BackendEngineer"
        return "END"

    def plan_issue(self, issue: str) -> dict[str, Any]:
        return self.start_project(issue).model_dump()

    def generate_backend_file(
        self,
        *,
        issue: str,
        task: Task,
        context: AgentContext | None = None,
    ) -> AgentState:
        state = AgentState(issue=issue, context=context or AgentContext(), tasks=[task])
        state.current_agent = self.name
        state.next_agent = "BackendEngineer"
        state.status = "generating_file"
        self._log(state, f"Selected Task {task.id}: {task.title}")
        self._log(state, "Delegating to BackendEngineer...")
        state = self.backend_engineer_agent.run(state)
        state.current_agent = self.name
        state.next_agent = "END"
        self._log(state, f"Generated {len(state.generated_files)} File...")
        return state
