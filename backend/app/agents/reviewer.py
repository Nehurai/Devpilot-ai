from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

from app.agents.base_agent import BaseAgent
from app.config.settings import settings
from app.models.state import AgentState, TimelineEvent, ReviewReport
from app.services.filesystem_service import FilesystemService
from app.services.gemini_service import GeminiService
from app.services.json_parser import parse_json_object, JSONParserError
from app.utils.prompt_loader import load_prompt


class ReviewerAgent(BaseAgent):
    def __init__(
        self,
        gemini_service: GeminiService | None = None,
        filesystem_service: FilesystemService | None = None,
    ) -> None:
        super().__init__(name="Reviewer", description="Conducts quality and compliance reviews on code changes")
        self.gemini_service = gemini_service
        self.filesystem_service = filesystem_service

    def _log(self, logs: list[str], message: str) -> None:
        logs.append(f"[Reviewer] {message}")

    def _build_prompt(self, state: AgentState) -> str:
        base_prompt = load_prompt("reviewer", "v1")
        
        # Load generated files content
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

# GENERATED FILES TO REVIEW
{files_context}
"""

    def run(self, state: AgentState) -> AgentState:
        started_at = datetime.now(timezone.utc)
        timer = perf_counter()
        
        self._log(state.logs, "Initiating senior code review...")
        prompt = self._build_prompt(state)
        
        service = self.gemini_service or GeminiService()
        raw_response = service.generate(prompt)
        
        try:
            payload = parse_json_object(raw_response)
            score = int(payload.get("score", 100))
            issues = payload.get("issues", [])
            recommendations = payload.get("recommendations", [])
            decision = payload.get("decision", "APPROVED")
            
            state.review_report = ReviewReport(
                score=score,
                issues=issues,
                recommendations=recommendations,
                decision=decision,
            )
            self._log(state.logs, f"Code Review completed. Score: {score}/100. Decision: {decision}.")
        except Exception as exc:
            self._log(state.logs, f"Failed to parse review report: {exc}")
            state.review_report = ReviewReport(
                score=0,
                issues=[f"Review failed to parse correctly: {exc}"],
                recommendations=["Fix the review parsing error."],
                decision="REJECTED",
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
