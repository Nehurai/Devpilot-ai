from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

from app.agents.base_agent import BaseAgent
from app.config.settings import settings
from app.models.state import AgentState, GeneratedFile, TimelineEvent
from app.services.code_parser import parse_generated_file_payload
from app.services.filesystem_service import FilesystemService
from app.services.gemini_service import GeminiService
from app.utils.prompt_loader import load_prompt


class FrontendEngineerAgent(BaseAgent):
    def __init__(
        self,
        gemini_service: GeminiService | None = None,
        filesystem_service: FilesystemService | None = None,
    ) -> None:
        super().__init__(
            name="FrontendEngineer",
            description="Generates frontend React/Next.js components and pages",
        )
        self.gemini_service = gemini_service
        self.filesystem_service = filesystem_service

    def _log(self, logs: list[str], message: str) -> None:
        logs.append(f"[FrontendEngineer] {message}")

    def _build_prompt(self, state: AgentState) -> str:
        try:
            base_prompt = load_prompt("frontend_engineer", "v1")
        except FileNotFoundError:
            base_prompt = (
                "You are a senior Frontend Engineer specializing in React and Next.js.\n"
                "Generate a production-ready TypeScript React component or page.\n"
                "Return JSON with keys: path (string, relative), content (string).\n"
                "Use Tailwind CSS for styling. Keep components small, typed, and accessible."
            )

        frontend_tasks = [
            t for t in state.tasks if t.owner in ("FrontendEngineer", "Frontend")
        ]
        tasks_summary = "\n".join(
            f"- [{t.id}] {t.title}: {t.description}" for t in frontend_tasks
        )

        return f"""{base_prompt}

# PROJECT CONTEXT
project_type: {state.context.project_type}
language: TypeScript
framework: Next.js 14 (App Router)
coding_style: {state.context.coding_style}
output_directory: {state.context.output_directory}

# FRONTEND TASKS
{tasks_summary}

# ISSUE
{state.issue}
"""

    def run(self, state: AgentState) -> AgentState:
        frontend_tasks = [
            t for t in state.tasks if t.owner in ("FrontendEngineer", "Frontend")
        ]
        if not frontend_tasks:
            self._log(state.logs, "No frontend tasks found — skipping.")
            return state

        started_at = datetime.now(timezone.utc)
        timer = perf_counter()

        self._log(state.logs, f"Generating {len(frontend_tasks)} frontend component(s)...")
        prompt = self._build_prompt(state)

        service = self.gemini_service or GeminiService()
        raw_response = service.generate(prompt)
        self._log(state.logs, "Received Gemini response...")

        try:
            payload = parse_generated_file_payload(raw_response)
            filesystem = self.filesystem_service or FilesystemService(
                Path(settings.GENERATED_OUTPUT_DIR)
            )
            absolute_path = filesystem.write_file(payload["path"], payload["content"])
            self._log(state.logs, f"Wrote frontend file: {absolute_path}")
            state.generated_files.append(
                GeneratedFile(
                    path=absolute_path,
                    status="CREATED",
                    agent=self.name,
                    task_id=frontend_tasks[0].id,
                )
            )
        except Exception as exc:
            self._log(state.logs, f"Failed to generate frontend file: {exc}")

        state.current_agent = self.name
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
