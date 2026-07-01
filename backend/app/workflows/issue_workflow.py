from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import List, Dict, Any


@dataclass
class Task:
    title: str
    description: str
    owner: str


class DevPilotWorkflow:
    """A lightweight orchestration workflow for the initial DevPilot MVP."""

    def __init__(self) -> None:
        self.agents = [
            {"name": "manager", "role": "orchestrates the workflow"},
            {"name": "planner", "role": "breaks the request into tasks"},
            {"name": "backend_engineer", "role": "implements the backend change"},
            {"name": "reviewer", "role": "checks quality and completeness"},
        ]

    def run(self, issue: str) -> Dict[str, Any]:
        if not issue or not issue.strip():
            return {
                "status": "completed",
                "manager_summary": "Need a clearer task before I can plan the work.",
                "tasks": [],
                "agents": self.agents,
            }

        normalized = issue.strip().lower()
        tasks: List[Task] = []

        if "jwt" in normalized or "auth" in normalized:
            tasks.extend(
                [
                    Task("Design authentication flow", "Define the auth strategy and expected endpoints.", "planner"),
                    Task("Implement auth middleware", "Add the backend logic for validating tokens.", "backend_engineer"),
                    Task("Add tests for auth", "Cover happy path and failure cases for authentication.", "reviewer"),
                    Task("Document auth usage", "Update the setup notes and API usage instructions.", "reviewer"),
                ]
            )
        else:
            tasks.extend(
                [
                    Task("Break down the feature request", "Create a clear implementation plan.", "planner"),
                    Task("Implement the core change", "Write the primary functionality for the requested feature.", "backend_engineer"),
                    Task("Validate the change", "Add tests and verify the behavior.", "reviewer"),
                    Task("Document the result", "Record the usage details and edge cases.", "reviewer"),
                ]
            )

        return {
            "status": "completed",
            "manager_summary": f"Managed workflow for: {issue}",
            "tasks": [asdict(task) for task in tasks],
            "agents": self.agents,
        }
