from __future__ import annotations

from pathlib import Path

from app.agents.base_agent import BaseAgent
from app.models.state import AgentState, Task
from app.services.gemini_service import GeminiService


class PlannerAgent(BaseAgent):
    name = "Planner"
    description = "Breaks a feature request into an execution plan"
    goal = "Convert an issue into a structured list of engineering tasks"

    def __init__(self, gemini_service: GeminiService | None = None) -> None:
        super().__init__()
        self.gemini_service = gemini_service or GeminiService()
        self.prompt_path = Path(__file__).resolve().parents[1] / "prompts" / "planner" / "v1.txt"

    def _load_prompt(self) -> str:
        return self.prompt_path.read_text(encoding="utf-8")

    def _build_prompt(self, issue: str) -> str:
        return f"{self._load_prompt()}\n\nUser request: {issue}"

    def run(self, state: AgentState) -> AgentState:
        prompt = self._build_prompt(state.issue)
        try:
            payload = self.gemini_service.generate_json(prompt)
            tasks = payload.get("tasks", [])
        except Exception:
            tasks = [
                {"id": 1, "title": "Create user model", "priority": "High"},
                {"id": 2, "title": "Implement authentication flow", "priority": "High"},
                {"id": 3, "title": "Write unit tests", "priority": "Medium"},
                {"id": 4, "title": "Document the feature", "priority": "Medium"},
            ]

        state.tasks = [Task(**task) for task in tasks]
        state.status = "planned"
        state.next_agent = "BackendEngineer"
        state.activity_feed.append(f"Planner generated {len(state.tasks)} tasks")
        return state
