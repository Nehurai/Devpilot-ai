from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

from app.agents.base_agent import BaseAgent
from app.config.settings import settings
from app.models.state import AgentState, GeneratedFile, TimelineEvent
from app.services.filesystem_service import FilesystemService
from app.services.gemini_service import GeminiService
from app.services.code_parser import parse_generated_file_payload
from app.utils.prompt_loader import load_prompt


class DocumentationEngineerAgent(BaseAgent):
    def __init__(
        self,
        gemini_service: GeminiService | None = None,
        filesystem_service: FilesystemService | None = None,
    ) -> None:
        super().__init__(name="DocumentationEngineer", description="Generates code and user-facing documentation")
        self.gemini_service = gemini_service
        self.filesystem_service = filesystem_service

    def _log(self, logs: list[str], message: str) -> None:
        logs.append(f"[DocumentationEngineer] {message}")

    def _build_prompt(self, state: AgentState) -> str:
        base_prompt = load_prompt("documentation_engineer", "v1")
        
        # Load generated files list
        files_list = "\n".join([f"- {gf.path}" for gf in state.generated_files])

        return f"""{base_prompt}

# PROJECT CONTEXT
project_type: {state.context.project_type}
language: {state.context.language}
framework: {state.context.framework}

# GENERATED CODE FILES
{files_list}
"""

    def run(self, state: AgentState) -> AgentState:
        started_at = datetime.now(timezone.utc)
        timer = perf_counter()
        
        self._log(state.logs, "Generating system documentation...")
        prompt = self._build_prompt(state)
        
        service = self.gemini_service or GeminiService()
        raw_response = service.generate(prompt)
        
        try:
            payload = parse_generated_file_payload(raw_response)
            filesystem = self.filesystem_service or FilesystemService(Path(settings.GENERATED_OUTPUT_DIR))
            absolute_path = filesystem.write_file(payload["path"], payload["content"])
            self._log(state.logs, f"Wrote Documentation File: {absolute_path}")
            
            # Register documentation file
            state.generated_files.append(
                GeneratedFile(path=absolute_path, status="CREATED", agent=self.name)
            )
        except Exception as exc:
            self._log(state.logs, f"Failed to generate documentation: {exc}")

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
