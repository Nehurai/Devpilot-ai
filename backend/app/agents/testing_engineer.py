from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

from app.agents.base_agent import BaseAgent
from app.config.settings import settings
from app.models.state import AgentState, GeneratedFile, TimelineEvent, TestReport
from app.services.code_parser import parse_generated_file_payload
from app.services.filesystem_service import FilesystemService
from app.services.terminal_service import TerminalService
from app.services.gemini_service import GeminiService
from app.utils.prompt_loader import load_prompt


class TestingEngineerAgent(BaseAgent):
    __test__ = False

    def __init__(
        self,
        gemini_service: GeminiService | None = None,
        filesystem_service: FilesystemService | None = None,
        terminal_service: TerminalService | None = None,
    ) -> None:
        super().__init__(name="TestingEngineer", description="Generates and executes tests for the codebase")
        self.gemini_service = gemini_service
        self.filesystem_service = filesystem_service
        self.terminal_service = terminal_service or TerminalService()

    def _log(self, logs: list[str], message: str) -> None:
        logs.append(f"[TestingEngineer] {message}")

    def _build_prompt(self, state: AgentState) -> str:
        base_prompt = load_prompt("testing_engineer", "v1")
        
        # Load generated files content for reference
        files_context = ""
        filesystem = self.filesystem_service or FilesystemService(Path(settings.GENERATED_OUTPUT_DIR))
        for gen_file in state.generated_files:
            try:
                content = filesystem.read_file(gen_file.path)
                files_context += f"\n\n# FILE: {gen_file.path}\n{content}\n"
            except Exception:
                pass

        return f"""{base_prompt}

# PROJECT CONTEXT
project_type: {state.context.project_type}
language: {state.context.language}
framework: {state.context.framework}

# GENERATED FILES FOR TESTING
{files_context}
"""

    def run(self, state: AgentState) -> AgentState:
        started_at = datetime.now(timezone.utc)
        timer = perf_counter()
        
        self._log(state.logs, "Preparing test prompt...")
        prompt = self._build_prompt(state)
        
        service = self.gemini_service or GeminiService()
        self._log(state.logs, "Calling Gemini to write test suite...")
        raw_response = service.generate(prompt)
        
        try:
            payload = parse_generated_file_payload(raw_response)
            filesystem = self.filesystem_service or FilesystemService(Path(settings.GENERATED_OUTPUT_DIR))
            absolute_path = filesystem.write_file(payload["path"], payload["content"])
            self._log(state.logs, f"Wrote Test File: {absolute_path}")
            
            # Register the new test file
            state.generated_files.append(
                GeneratedFile(path=absolute_path, status="CREATED", agent=self.name)
            )
        except Exception as exc:
            self._log(state.logs, f"Failed to generate test file: {exc}. Marking tests as failed.")
            state.test_report = TestReport(
                success=False,
                passed_count=0,
                failed_count=1,
                output=str(exc),
            )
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

        # Run the test suite
        self._log(state.logs, "Executing pytest suite...")
        test_results = self.terminal_service.run_pytest()
        
        state.test_report = TestReport(
            success=test_results["success"],
            passed_count=test_results["passed_count"],
            failed_count=test_results["failed_count"],
            output=test_results["output"],
        )
        self._log(state.logs, f"Pytest exit status: success={test_results['success']}, passed={test_results['passed_count']}, failed={test_results['failed_count']}")
        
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
