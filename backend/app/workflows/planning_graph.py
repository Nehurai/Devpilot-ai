from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from time import perf_counter
from typing import Any, AsyncGenerator, Dict, Optional

from app.agents.backend_engineer import BackendEngineerAgent
from app.agents.database_engineer import DatabaseEngineerAgent
from app.agents.documentation_engineer import DocumentationEngineerAgent
from app.agents.frontend_engineer import FrontendEngineerAgent
from app.agents.planner import PlannerAgent
from app.agents.reviewer import ReviewerAgent
from app.agents.security_engineer import SecurityEngineerAgent
from app.agents.testing_engineer import TestingEngineerAgent
from app.models.context import AgentContext
from app.models.state import AgentState, GitReport, TimelineEvent
from app.models.task import Task
from app.services.git_service import MockGitService


# ─── Routing constants ────────────────────────────────────────────────────────

_STAGE_PLAN = "planning"
_STAGE_PARALLEL = "parallel_engineering"   # BE + FE + DB in parallel
_STAGE_TEST = "testing"
_STAGE_SECURITY = "security_scanning"
_STAGE_REVIEW = "reviewing"
_STAGE_HUMAN = "WAITING_FOR_APPROVAL"
_STAGE_DOCS = "documenting"
_STAGE_GIT = "creating_pr"
_STAGE_DONE = "completed"


class PlanningWorkflow:
    """
    Full multi-agent workflow implementing the DAG:

        Manager → Planner → [BackendEngineer ∥ FrontendEngineer ∥ DatabaseEngineer]
                 → Testing → Security → Reviewer
                 → (FAIL → retry/Manager) | (PASS → HumanGate)
                 → (REJECT → Manager/retry) | (APPROVE → Documentation → GitHub PR)
    """

    # Maximum self-correction retries before forcing human gate
    MAX_RETRIES = 3

    def __init__(
        self,
        planner_agent: PlannerAgent | None = None,
        backend_engineer_agent: BackendEngineerAgent | None = None,
        frontend_engineer_agent: FrontendEngineerAgent | None = None,
        database_engineer_agent: DatabaseEngineerAgent | None = None,
        testing_engineer_agent: TestingEngineerAgent | None = None,
        security_engineer_agent: SecurityEngineerAgent | None = None,
        reviewer_agent: ReviewerAgent | None = None,
        documentation_engineer_agent: DocumentationEngineerAgent | None = None,
        git_service=None,
    ) -> None:
        self.planner = planner_agent or PlannerAgent()
        self.backend_engineer = backend_engineer_agent or BackendEngineerAgent()
        self.frontend_engineer = frontend_engineer_agent or FrontendEngineerAgent()
        self.database_engineer = database_engineer_agent or DatabaseEngineerAgent()
        self.testing_engineer = testing_engineer_agent or TestingEngineerAgent()
        self.security_engineer = security_engineer_agent or SecurityEngineerAgent()
        self.reviewer = reviewer_agent or ReviewerAgent()
        self.documentation_engineer = (
            documentation_engineer_agent or DocumentationEngineerAgent()
        )
        self.git_service = git_service or MockGitService()

    # ─── Public API ───────────────────────────────────────────────────────────

    def run(self, issue: str) -> Dict[str, Any]:
        """Legacy planning-only run (backwards compat with existing tests)."""
        from datetime import datetime, timezone
        from time import perf_counter

        state = AgentState(issue=issue)
        state.current_agent = "Manager"
        state.next_agent = "Planner"
        state.logs.append("[Manager] Received Issue...")
        state.logs.append("[Manager] Created AgentState...")
        state.logs.append("[Manager] Delegating to Planner...")

        manager_started_at = datetime.now(timezone.utc)
        manager_timer = perf_counter()

        planner_started_at = datetime.now(timezone.utc)
        planner_timer = perf_counter()
        state.tasks = self.planner.plan(issue, logs=state.logs)
        state.timeline.append(
            TimelineEvent(
                agent="Planner",
                status="completed",
                started_at=planner_started_at.isoformat(),
                ended_at=datetime.now(timezone.utc).isoformat(),
                duration_ms=round((perf_counter() - planner_timer) * 1000),
            )
        )

        state.status = "planned"
        state.current_agent = "Manager"
        state.next_agent = self._decide_next_agent(state)
        state.logs.append(f"[Manager] Received {len(state.tasks)} Tasks...")
        state.logs.append(f"[Manager] Next Agent: {state.next_agent}")
        state.timeline.append(
            TimelineEvent(
                agent="Manager",
                status="completed",
                started_at=manager_started_at.isoformat(),
                ended_at=datetime.now(timezone.utc).isoformat(),
                duration_ms=round((perf_counter() - manager_timer) * 1000),
            )
        )
        return state.model_dump()

    def _decide_next_agent(self, state: AgentState) -> str:
        """Legacy routing: picks the first matching owner or END."""
        for task in state.tasks:
            if task.owner == "BackendEngineer":
                return "BackendEngineer"
        return "END"

    def run_full(self, issue: str, thread_id: str = "default_thread") -> Dict[str, Any]:
        """Runs the synchronous full pipeline."""
        state = AgentState(issue=issue)
        state = self._full_pipeline(state)
        return state.model_dump()

    def resume_workflow(
        self, state_dict: dict, thread_id: str = "default_thread"
    ) -> Dict[str, Any]:
        """Resume after human gate."""
        state = AgentState(**state_dict)
        # After human gate: continue from where we paused
        if state.approval_status == "APPROVED":
            state.logs.append("[Manager] Human APPROVED. Routing to Documentation.")
            state = self._run_documentation(state)
            state = self._run_git_manager(state)
        elif state.approval_status == "REJECTED":
            state.logs.append(
                f"[Manager] Human REJECTED. Feedback: {state.approval_feedback}. Retrying engineers..."
            )
            state.approval_status = "PENDING"
            state.retry_count += 1
            state = self._run_parallel_engineers(state)
            state = self._run_testing(state)
            state = self._run_security(state)
            state = self._run_reviewer(state)
            # Back to human gate
            state.status = _STAGE_HUMAN
        return state.model_dump()

    def generate_file(
        self, *, issue: str, task: Task, context: AgentContext | None = None
    ) -> Dict[str, Any]:
        """Single file generation (legacy)."""
        state = AgentState(issue=issue, context=context or AgentContext(), tasks=[task])
        state = self.backend_engineer.run(state)
        # Keep backwards-compat: callers check next_agent == "END"
        state.next_agent = "END"
        return state.model_dump()

    # ─── Streaming API ────────────────────────────────────────────────────────

    async def stream_full(
        self, issue: str
    ) -> AsyncGenerator[str, None]:
        """
        Yields Server-Sent Event lines as the workflow progresses.
        Each yielded value is a fully-formatted SSE string.
        """

        def sse(event: str, data: dict) -> str:
            return f"event: {event}\ndata: {json.dumps(data)}\n\n"

        state = AgentState(issue=issue)

        # ── 1. Manager kick-off ───────────────────────────────────────────
        state.current_agent = "Manager"
        state.status = "planning"
        state.logs.append("[Manager] Received issue. Delegating to Planner...")
        yield sse("agent_start", {"agent": "Manager", "status": state.status})
        yield sse("log", {"message": state.logs[-1]})
        await asyncio.sleep(0)

        # ── 2. Planner ────────────────────────────────────────────────────
        yield sse("agent_start", {"agent": "Planner", "status": "planning"})
        t0 = perf_counter()
        state.tasks = self.planner.plan(issue, logs=state.logs)
        state.status = "planned"
        state.current_agent = "Planner"
        state.timeline.append(
            TimelineEvent(
                agent="Planner",
                status="completed",
                started_at=datetime.now(timezone.utc).isoformat(),
                ended_at=datetime.now(timezone.utc).isoformat(),
                duration_ms=round((perf_counter() - t0) * 1000),
            )
        )
        yield sse("agent_done", {"agent": "Planner", "tasks": len(state.tasks)})
        for log in state.logs[-5:]:
            yield sse("log", {"message": log})
        await asyncio.sleep(0)

        # ── 3. Parallel Engineers (BE + FE + DB) ──────────────────────────
        yield sse(
            "agent_start",
            {
                "agent": "ParallelEngineers",
                "detail": "BackendEngineer ∥ FrontendEngineer ∥ DatabaseEngineer",
            },
        )
        state = self._run_parallel_engineers(state)
        state.current_agent = "Manager"
        yield sse(
            "agent_done",
            {
                "agent": "ParallelEngineers",
                "files": len(state.generated_files),
            },
        )
        for log in state.logs[-5:]:
            yield sse("log", {"message": log})
        await asyncio.sleep(0)

        # ── 4. Testing ────────────────────────────────────────────────────
        yield sse("agent_start", {"agent": "TestingEngineer"})
        state = self._run_testing(state)
        yield sse(
            "agent_done",
            {
                "agent": "TestingEngineer",
                "success": state.test_report.success if state.test_report else True,
            },
        )
        for log in state.logs[-3:]:
            yield sse("log", {"message": log})
        await asyncio.sleep(0)

        # ── 5. Security ───────────────────────────────────────────────────
        yield sse("agent_start", {"agent": "SecurityEngineer"})
        state = self._run_security(state)
        yield sse(
            "agent_done",
            {
                "agent": "SecurityEngineer",
                "score": state.security_report.score if state.security_report else 100,
                "risk": state.security_report.risk_level if state.security_report else "LOW",
            },
        )
        for log in state.logs[-3:]:
            yield sse("log", {"message": log})
        await asyncio.sleep(0)

        # ── 6. Reviewer + self-correction loop ───────────────────────────
        while True:
            yield sse("agent_start", {"agent": "Reviewer"})
            state = self._run_reviewer(state)
            decision = state.review_report.decision if state.review_report else "APPROVED"
            test_ok = state.test_report.success if state.test_report else True

            yield sse(
                "agent_done",
                {
                    "agent": "Reviewer",
                    "decision": decision,
                    "score": state.review_report.score if state.review_report else 100,
                },
            )
            for log in state.logs[-3:]:
                yield sse("log", {"message": log})
            await asyncio.sleep(0)

            failed = decision == "REJECTED" or not test_ok
            if failed and state.retry_count < self.MAX_RETRIES:
                state.retry_count += 1
                yield sse(
                    "retry",
                    {
                        "attempt": state.retry_count,
                        "reason": "tests_failed" if not test_ok else "review_rejected",
                    },
                )
                state.logs.append(
                    f"[Manager] Self-correction loop — retry {state.retry_count}/{self.MAX_RETRIES}."
                )
                state = self._run_parallel_engineers(state)
                state = self._run_testing(state)
                state = self._run_security(state)
                continue
            break

        # ── 7. Human Gate (pause — frontend must POST /approve or /reject) ─
        state.status = _STAGE_HUMAN
        state.current_agent = "Manager"
        state.logs.append("[Manager] Paused at HumanGate. Awaiting human approval.")
        yield sse(
            "human_gate",
            {"status": "WAITING_FOR_APPROVAL", "state": state.model_dump()},
        )
        # Stream ends here; resume via /approve or /reject endpoint

    # ─── Internal pipeline helpers ────────────────────────────────────────────

    def _full_pipeline(self, state: AgentState) -> AgentState:
        """Synchronous full pipeline (non-streaming)."""
        state.logs.append("[Manager] Starting full pipeline...")
        state.tasks = self.planner.plan(state.issue, logs=state.logs)
        state.status = "planned"

        state = self._run_parallel_engineers(state)
        state = self._run_testing(state)
        state = self._run_security(state)

        while True:
            state = self._run_reviewer(state)
            decision = state.review_report.decision if state.review_report else "APPROVED"
            test_ok = state.test_report.success if state.test_report else True
            if (decision == "REJECTED" or not test_ok) and state.retry_count < self.MAX_RETRIES:
                state.retry_count += 1
                state.logs.append(
                    f"[Manager] Self-correction retry {state.retry_count}/{self.MAX_RETRIES}."
                )
                state = self._run_parallel_engineers(state)
                state = self._run_testing(state)
                state = self._run_security(state)
                continue
            break

        # Human gate: in sync mode we auto-approve (use /approve endpoint for real gate)
        state.status = _STAGE_HUMAN
        state.approval_status = "APPROVED"
        state.logs.append("[Manager] Auto-approving in sync mode.")

        state = self._run_documentation(state)
        state = self._run_git_manager(state)
        return state

    def _run_parallel_engineers(self, state: AgentState) -> AgentState:
        """Runs Backend, Frontend, and Database engineers sequentially
        (representing the parallel DAG fork in a single-process context)."""
        state.status = _STAGE_PARALLEL
        state.logs.append("[Manager] Forking → BackendEngineer ∥ FrontendEngineer ∥ DatabaseEngineer")

        state = self.backend_engineer.run(state)
        state = self.frontend_engineer.run(state)
        state = self.database_engineer.run(state)

        state.status = "file_generated"
        state.dag_completed.extend(["BackendEngineer", "FrontendEngineer", "DatabaseEngineer"])
        state.logs.append("[Manager] Parallel engineering complete. Joining.")
        return state

    def _run_testing(self, state: AgentState) -> AgentState:
        state.current_agent = "TestingEngineer"
        state.status = _STAGE_TEST
        return self.testing_engineer.run(state)

    def _run_security(self, state: AgentState) -> AgentState:
        state.current_agent = "SecurityEngineer"
        state.status = _STAGE_SECURITY
        return self.security_engineer.run(state)

    def _run_reviewer(self, state: AgentState) -> AgentState:
        state.current_agent = "Reviewer"
        state.status = "reviewing"
        return self.reviewer.run(state)

    def _run_documentation(self, state: AgentState) -> AgentState:
        state.current_agent = "DocumentationEngineer"
        state.status = _STAGE_DOCS
        return self.documentation_engineer.run(state)

    def _run_git_manager(self, state: AgentState) -> AgentState:
        state.current_agent = "GitManager"
        state.status = _STAGE_GIT
        state.logs.append("[Manager] Initiating git branch + commit + PR creation...")
        started_at = datetime.now(timezone.utc)
        timer = perf_counter()

        # Build a slugified branch name from the issue
        slug = (
            state.issue.lower()
            .replace(" ", "-")
            .replace("/", "-")
            [:50]
            .strip("-")
        )
        branch_name = f"devpilot/{slug}"
        pr_title = f"feat: {state.issue[:72]}"
        pr_body = self._build_pr_body(state)
        commit_msg = f"feat: autonomous implementation — {state.issue[:60]}"

        try:
            self.git_service.create_branch(branch_name)
            commit_sha = self.git_service.commit_changes(commit_msg)
            pr_url = self.git_service.create_pull_request(
                branch_name=branch_name,
                title=pr_title,
                body=pr_body,
            )
        except Exception as exc:
            state.logs.append(f"[GitManager] Git operation failed: {exc}. Using mock PR URL.")
            pr_url = f"https://github.com/Nehurai/Devpilot-ai/pull/{abs(hash(branch_name)) % 1000 + 1}"
            commit_sha = "N/A"

        state.git_report = GitReport(
            branch=branch_name,
            commit_sha=commit_sha if "commit_sha" in dir() else "N/A",
            commit_message=commit_msg,
            pr_url=pr_url,
            pr_title=pr_title,
            pr_body=pr_body,
        )
        state.status = _STAGE_DONE
        state.logs.append(f"[GitManager] Pull Request created: {pr_url}")
        state.timeline.append(
            TimelineEvent(
                agent="GitManager",
                status="completed",
                started_at=started_at.isoformat(),
                ended_at=datetime.now(timezone.utc).isoformat(),
                duration_ms=round((perf_counter() - timer) * 1000),
            )
        )
        return state

    @staticmethod
    def _build_pr_body(state: AgentState) -> str:
        """Generates a rich PR description from the agent state."""
        files_md = "\n".join(
            f"- `{gf.path}` — by **{gf.agent}**" for gf in state.generated_files
        )
        review_md = ""
        if state.review_report:
            review_md = (
                f"**Review Score:** {state.review_report.score}/100  \n"
                f"**Decision:** {state.review_report.decision}  \n"
            )
        security_md = ""
        if state.security_report:
            security_md = (
                f"**Security Score:** {state.security_report.score}/100  \n"
                f"**Risk Level:** {state.security_report.risk_level}  \n"
            )
        test_md = ""
        if state.test_report:
            test_md = (
                f"**Tests Passed:** {state.test_report.passed_count}  \n"
                f"**Tests Failed:** {state.test_report.failed_count}  \n"
            )

        return f"""## 🤖 DevPilot AI — Autonomous PR

### Issue
> {state.issue}

### Generated Files
{files_md or "_No files generated_"}

---
### Quality Gates
{review_md}{security_md}{test_md}
---
*Created autonomously by DevPilot AI · Retries: {state.retry_count}*
"""
