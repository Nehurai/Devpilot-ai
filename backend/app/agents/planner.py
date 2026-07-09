from __future__ import annotations

from app.agents.base_agent import BaseAgent
from app.models.state import AgentState
from app.models.task import Task
from app.services.gemini_service import GeminiService
from app.services.json_parser import JSONParserError, parse_task_payload
from app.utils.prompt_loader import load_prompt


class PlannerAgent(BaseAgent):
    def __init__(self, gemini_service: GeminiService | None = None) -> None:
        super().__init__(name="Planner", description="Breaks a feature request into an execution plan")
        self.gemini_service = gemini_service

    def _load_prompt(self) -> str:
        return load_prompt("planner", "v1")

    def _build_prompt(self, issue: str) -> str:
        return f"{self._load_prompt()}\n\n# USER ISSUE\n{issue}"

    def _log(self, logs: list[str], message: str) -> None:
        logs.append(f"[Planner] {message}")

    def _generate_payload(self, prompt: str, logs: list[str], *, max_attempts: int = 2) -> dict:
        service = self.gemini_service or GeminiService()
        last_error: Exception | None = None

        for attempt in range(1, max_attempts + 1):
            self._log(logs, f"Calling Gemini... attempt {attempt}")
            raw_response = service.generate(prompt)
            self._log(logs, "Received Response...")
            self._log(logs, "Parsing JSON...")
            try:
                return parse_task_payload(raw_response)
            except JSONParserError as exc:
                last_error = exc
                self._log(logs, f"Invalid JSON payload: {exc}")
                if attempt < max_attempts:
                    self._log(logs, "Retrying Gemini once...")

        raise last_error or JSONParserError("Gemini did not return a valid task payload.")

    def _tasks_from_payload(self, payload: dict) -> list[Task]:
        return [
            Task(
                id=task["id"],
                title=task["title"],
                description=task.get("description", ""),
                priority=task["priority"],
                status="PENDING",
                owner=task["owner"],
                estimated_minutes=task["estimated_minutes"],
                depends_on=task["depends_on"],
            )
            for task in payload["tasks"]
        ]

    def plan(self, issue: str, logs: list[str] | None = None) -> list[Task]:
        planner_logs = logs if logs is not None else []
        self._log(planner_logs, "Loading Prompt...")
        prompt = self._build_prompt(issue)
        payload = self._generate_payload(prompt, planner_logs)
        self._log(planner_logs, "Parsed JSON...")
        tasks = self._tasks_from_payload(payload)
        self._log(planner_logs, f"Generated {len(tasks)} Tasks...")
        return tasks

    def run(self, state: AgentState) -> AgentState:
        state.current_agent = self.name
        state.tasks = self.plan(state.issue, logs=state.logs)
        state.status = "planned"
        return state
