from __future__ import annotations

from typing import List, Dict, Any

from app.prompts.planner_prompt import build_planner_prompt
from app.services.gemini_service import GeminiService


class PlannerAgent:
    def __init__(self, gemini_service: GeminiService | None = None) -> None:
        self.gemini_service = gemini_service or GeminiService()

    def plan(self, issue: str) -> List[Dict[str, Any]]:
        prompt = build_planner_prompt(issue)
        payload = self.gemini_service.generate_json(prompt)
        tasks = payload.get("tasks", [])
        normalized_tasks: List[Dict[str, Any]] = []
        for index, task in enumerate(tasks, start=1):
            normalized_tasks.append(
                {
                    "id": task.get("id", index),
                    "title": task.get("title", f"Task {index}"),
                    "priority": task.get("priority", "Medium"),
                    "status": "pending",
                }
            )
        return normalized_tasks
