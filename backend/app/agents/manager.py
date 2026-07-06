from __future__ import annotations

from typing import Any, Dict, List

from app.agents.planner import PlannerAgent


class ManagerAgent:
    def __init__(self, planner_agent: PlannerAgent | None = None) -> None:
        self.planner_agent = planner_agent or PlannerAgent()

    def plan_issue(self, issue: str) -> Dict[str, Any]:
        tasks = self.planner_agent.plan(issue)
        return {
            "issue": issue,
            "tasks": tasks,
            "current_agent": "Manager",
            "completed_tasks": [],
            "status": "planned",
            "next_agent": "BackendEngineer",
        }
