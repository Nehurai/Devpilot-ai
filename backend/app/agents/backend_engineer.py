from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

from app.agents.base_agent import BaseAgent
from app.config.settings import settings
from app.models.context import AgentContext
from app.models.state import AgentState, GeneratedFile, TimelineEvent
from app.models.task import Task
from app.services.code_parser import parse_generated_file_payload
from app.services.filesystem_service import FilesystemService
from app.services.gemini_service import GeminiService
from app.utils.prompt_loader import load_prompt


class BackendEngineerAgent(BaseAgent):
    def __init__(
        self,
        gemini_service: GeminiService | None = None,
        filesystem_service: FilesystemService | None = None,
    ) -> None:
        super().__init__(name="BackendEngineer", description="Generates backend source files for planned tasks")
        self.gemini_service = gemini_service
        self.filesystem_service = filesystem_service

    def _log(self, logs: list[str], message: str) -> None:
        logs.append(f"[BackendEngineer] {message}")

    def _build_prompt(self, task: Task, context: AgentContext) -> str:
        base_prompt = load_prompt("backend_engineer", "v1")
        return f"""{base_prompt}

# PROJECT CONTEXT
project_type: {context.project_type}
language: {context.language}
framework: {context.framework}
coding_style: {context.coding_style}
output_directory: {context.output_directory}

# TASK
id: {task.id}
title: {task.title}
description: {task.description}
owner: {task.owner}
"""

    def generate_file(self, task: Task, context: AgentContext, logs: list[str] | None = None) -> GeneratedFile:
        backend_logs = logs if logs is not None else []
        self._log(backend_logs, f"Generating file for task {task.id}: {task.title}")
        prompt = self._build_prompt(task, context)

        service = self.gemini_service or GeminiService()
        raw_response = service.generate(prompt)
        self._log(backend_logs, "Received Response...")

        payload = parse_generated_file_payload(raw_response)
        filesystem = self.filesystem_service or FilesystemService(Path(settings.GENERATED_OUTPUT_DIR))
        absolute_path = filesystem.write_file(payload["path"], payload["content"])
        self._log(backend_logs, f"Wrote File: {absolute_path}")

        return GeneratedFile(path=absolute_path, status="CREATED", agent=self.name, task_id=task.id)

    def run(self, state: AgentState) -> AgentState:
        backend_tasks = [task for task in state.tasks if task.owner == self.name]
        if not backend_tasks:
            state.logs.append("[BackendEngineer] No backend task selected.")
            return state

        started_at = datetime.now(timezone.utc)
        timer = perf_counter()

        # Simple topological sort
        sorted_tasks = []
        visited = set()
        
        def visit(task_id: int):
            if task_id in visited:
                return
            visited.add(task_id)
            task = next((t for t in backend_tasks if t.id == task_id), None)
            if task:
                for dep_id in task.depends_on:
                    visit(dep_id)
                sorted_tasks.append(task)
                
        for task in backend_tasks:
            visit(task.id)

        for task in sorted_tasks:
            generated_file = self.generate_file(task, state.context, logs=state.logs)
            state.generated_files.append(generated_file)

        state.current_agent = self.name
        state.status = "file_generated"
        state.timeline.append(
            TimelineEvent(
                agent=self.name,
                status="completed",
                started_at=started_at.isoformat(),
                ended_at=datetime.now(timezone.utc).isoformat(),
                duration_ms=round((perf_counter() - timer) * 1000),
            )
        )
        return state
