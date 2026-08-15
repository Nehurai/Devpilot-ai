from __future__ import annotations

from datetime import datetime, timezone
from time import perf_counter
from typing import Any, Dict

from langgraph.graph import END, StateGraph

from app.agents.backend_engineer import BackendEngineerAgent
from app.agents.manager import ManagerAgent
from app.agents.planner import PlannerAgent
from app.agents.testing_engineer import TestingEngineerAgent
from app.agents.security_engineer import SecurityEngineerAgent
from app.agents.reviewer import ReviewerAgent
from app.agents.documentation_engineer import DocumentationEngineerAgent
from app.models.context import AgentContext
from app.models.state import AgentState, TimelineEvent, GitReport
from app.models.task import Task
from app.services.git_service import GitService


class PlanningWorkflow:
    def __init__(
        self,
        planner_agent: PlannerAgent | None = None,
        backend_engineer_agent: BackendEngineerAgent | None = None,
        testing_engineer_agent: TestingEngineerAgent | None = None,
        security_engineer_agent: SecurityEngineerAgent | None = None,
        reviewer_agent: ReviewerAgent | None = None,
        documentation_engineer_agent: DocumentationEngineerAgent | None = None,
    ) -> None:
        self.manager = ManagerAgent(
            planner_agent=planner_agent,
            backend_engineer_agent=backend_engineer_agent,
        )
        self.planner = planner_agent or PlannerAgent()
        self.backend_engineer = backend_engineer_agent or BackendEngineerAgent()
        self.testing_engineer = testing_engineer_agent or TestingEngineerAgent()
        self.security_engineer = security_engineer_agent or SecurityEngineerAgent()
        self.reviewer = reviewer_agent or ReviewerAgent()
        self.documentation_engineer = documentation_engineer_agent or DocumentationEngineerAgent()
        self.git_service = GitService()
        
        # Build graphs
        self.planning_graph = self._build_planning_graph()
        self.full_graph = self._build_full_graph()

    def _build_planning_graph(self) -> Any:
        workflow = StateGraph(AgentState)
        workflow.add_node("manager", self._run_manager_legacy)
        workflow.set_entry_point("manager")
        workflow.add_edge("manager", END)
        return workflow.compile()

    def _run_manager_legacy(self, state: AgentState) -> AgentState:
        return self.manager.start_project(state.issue)

    def _build_full_graph(self) -> Any:
        workflow = StateGraph(AgentState)
        
        # Add nodes
        workflow.add_node("manager", self._run_manager)
        workflow.add_node("planner", self._run_planner)
        workflow.add_node("backend_engineer", self._run_backend_engineer)
        workflow.add_node("security_engineer", self._run_security_engineer)
        workflow.add_node("testing_engineer", self._run_testing_engineer)
        workflow.add_node("reviewer", self._run_reviewer)
        workflow.add_node("human_gate", self._run_human_gate)
        workflow.add_node("documentation_engineer", self._run_documentation_engineer)
        workflow.add_node("git_manager", self._run_git_manager)

        # Set entry
        workflow.set_entry_point("manager")

        # Define transitions
        workflow.add_edge("manager", "planner")
        workflow.add_edge("planner", "backend_engineer")
        workflow.add_edge("backend_engineer", "security_engineer")
        workflow.add_edge("security_engineer", "testing_engineer")
        workflow.add_edge("testing_engineer", "reviewer")
        
        # Reviewer routing: loops back to BackendEngineer or proceeds to HumanGate
        workflow.add_conditional_edges(
            "reviewer",
            self._decide_after_review,
            {
                "retry": "backend_engineer",
                "proceed": "human_gate",
            }
        )
        
        # Human Gate routing: pauses, retries, or proceeds to docs
        workflow.add_conditional_edges(
            "human_gate",
            self._decide_after_human_gate,
            {
                "pause": END,
                "retry": "backend_engineer",
                "proceed": "documentation_engineer",
            }
        )
        
        workflow.add_edge("documentation_engineer", "git_manager")
        workflow.add_edge("git_manager", END)
        
        return workflow.compile()

    # Node Implementations for Full Graph
    def _run_manager(self, state: AgentState) -> AgentState:
        state.current_agent = "Manager"
        state.status = "planning"
        state.logs.append("[Manager] Project workflow initiated.")
        return state

    def _run_planner(self, state: AgentState) -> AgentState:
        state.current_agent = "Planner"
        state.logs.append("[Planner] Generating tasks...")
        started_at = datetime.now(timezone.utc)
        timer = perf_counter()
        
        state.tasks = self.planner.plan(state.issue, logs=state.logs)
        state.status = "planned"
        
        state.timeline.append(
            TimelineEvent(
                agent="Planner",
                status="completed",
                started_at=started_at.isoformat(),
                ended_at=datetime.now(timezone.utc).isoformat(),
                duration_ms=round((perf_counter() - timer) * 1000),
            )
        )
        return state

    def _run_backend_engineer(self, state: AgentState) -> AgentState:
        state.current_agent = "BackendEngineer"
        state.status = "generating_code"
        
        has_failed_tests = state.test_report and not state.test_report.success
        is_review_rejected = state.review_report and state.review_report.decision == "REJECTED"
        if has_failed_tests or is_review_rejected:
            state.retry_count += 1
            state.logs.append(f"[Manager] Self-correction loop: retry attempt {state.retry_count}/3.")
            
        return self.backend_engineer.run(state)

    def _run_security_engineer(self, state: AgentState) -> AgentState:
        state.current_agent = "SecurityEngineer"
        state.status = "security_scanning"
        return self.security_engineer.run(state)

    def _run_testing_engineer(self, state: AgentState) -> AgentState:
        state.current_agent = "TestingEngineer"
        state.status = "testing"
        return self.testing_engineer.run(state)

    def _run_reviewer(self, state: AgentState) -> AgentState:
        state.current_agent = "Reviewer"
        state.status = "reviewing"
        return self.reviewer.run(state)

    def _decide_after_review(self, state: AgentState) -> str:
        has_failed_tests = state.test_report and not state.test_report.success
        is_review_rejected = state.review_report and state.review_report.decision == "REJECTED"
        
        if (has_failed_tests or is_review_rejected) and state.retry_count < 3:
            return "retry"
        
        return "proceed"

    def _run_human_gate(self, state: AgentState) -> AgentState:
        state.current_agent = "Manager"
        if state.approval_status == "PENDING":
            state.status = "WAITING_FOR_APPROVAL"
            state.next_agent = "HumanApproval"
            state.logs.append("[Manager] Workflow paused. Waiting for human approval of changes.")
        elif state.approval_status == "APPROVED":
            state.status = "APPROVED"
            state.logs.append("[Manager] Human approved changes. Proceeding to final documentation.")
        elif state.approval_status == "REJECTED":
            state.status = "REJECTED"
            state.logs.append(f"[Manager] Human rejected changes. Feedback: {state.approval_feedback}. Routing back to BackendEngineer.")
        return state

    def _decide_after_human_gate(self, state: AgentState) -> str:
        if state.approval_status == "PENDING":
            return "pause"
        elif state.approval_status == "REJECTED":
            state.approval_status = "PENDING"
            return "retry"
        return "proceed"

    def _run_documentation_engineer(self, state: AgentState) -> AgentState:
        state.current_agent = "DocumentationEngineer"
        state.status = "documenting"
        return self.documentation_engineer.run(state)

    def _run_git_manager(self, state: AgentState) -> AgentState:
        state.current_agent = "Manager"
        state.status = "creating_pr"
        state.logs.append("[Manager] Initiating git & pull request creation...")
        started_at = datetime.now(timezone.utc)
        timer = perf_counter()
        
        branch_name = "devpilot/auth-jwt"
        commit_msg = f"feat: autonomous implementation for {state.issue}"
        
        self.git_service.create_branch(branch_name)
        self.git_service.commit_changes(commit_msg)
        pr_url = self.git_service.create_pull_request(branch_name, commit_msg)
        
        state.git_report = GitReport(
            branch=branch_name,
            commit_message=commit_msg,
            pr_url=pr_url,
        )
        state.status = "completed"
        state.logs.append(f"[Manager] Pull Request successfully created at: {pr_url}")
        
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

    def run(self, issue: str) -> Dict[str, Any]:
        """Runs the legacy planning graph for backwards compatibility."""
        initial_state = AgentState(issue=issue)
        result = self.planning_graph.invoke(initial_state)
        return result.model_dump() if hasattr(result, "model_dump") else result

    def run_full(self, issue: str) -> Dict[str, Any]:
        """Runs the full multi-agent engineering graph."""
        initial_state = AgentState(issue=issue)
        result = self.full_graph.invoke(initial_state)
        return result.model_dump() if hasattr(result, "model_dump") else result

    def resume_workflow(self, state_dict: dict) -> Dict[str, Any]:
        """Resumes the full graph workflow from a paused state."""
        state = AgentState(**state_dict)
        result = self.full_graph.invoke(state)
        return result.model_dump() if hasattr(result, "model_dump") else result

    def generate_file(self, *, issue: str, task: Task, context: AgentContext | None = None) -> Dict[str, Any]:
        return self.manager.generate_backend_file(issue=issue, task=task, context=context).model_dump()
