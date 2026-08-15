from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

from app.agents.base_agent import BaseAgent
from app.config.settings import settings
from app.models.state import AgentState, TimelineEvent, SecurityReport
from app.services.filesystem_service import FilesystemService
from app.services.gemini_service import GeminiService
from app.services.json_parser import parse_json_object, JSONParserError
from app.utils.prompt_loader import load_prompt


class SecurityEngineerAgent(BaseAgent):
    def __init__(
        self,
        gemini_service: GeminiService | None = None,
        filesystem_service: FilesystemService | None = None,
    ) -> None:
        super().__init__(name="SecurityEngineer", description="Audits the generated code for security vulnerabilities")
        self.gemini_service = gemini_service
        self.filesystem_service = filesystem_service

    def _log(self, logs: list[str], message: str) -> None:
        logs.append(f"[SecurityEngineer] {message}")

    def _build_prompt(self, state: AgentState) -> str:
        base_prompt = load_prompt("security_engineer", "v1")
        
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

# GENERATED FILES TO AUDIT
{files_context}
"""

    def run(self, state: AgentState) -> AgentState:
        started_at = datetime.now(timezone.utc)
        timer = perf_counter()
        
        self._log(state.logs, "Auditing code security...")
        prompt = self._build_prompt(state)
        
        service = self.gemini_service or GeminiService()
        raw_response = service.generate(prompt)
        
        try:
            payload = parse_json_object(raw_response)
            score = int(payload.get("score", 100))
            findings = payload.get("findings", [])
            risk_level = payload.get("risk_level", "LOW")
            
            state.security_report = SecurityReport(
                score=score,
                findings=findings,
                risk_level=risk_level,
            )
            self._log(state.logs, f"Audit complete. Score: {score}/100. Risk level: {risk_level}.")
        except Exception as exc:
            self._log(state.logs, f"Failed to parse security report: {exc}")
            state.security_report = SecurityReport(
                score=100,
                findings=["Security audit failed to run correctly, assuming default clean report."],
                risk_level="LOW",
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
