from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

# Insert backend directory to path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.models.context import AgentContext
from app.models.state import AgentState, GeneratedFile, TimelineEvent, TestReport, ReviewReport, SecurityReport, GitReport
from app.models.task import Task
from app.workflows.planning_graph import PlanningWorkflow


def get_field(obj: Any, key: str, default: Any = None) -> Any:
    if obj is None:
        return default
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


class MockPlannerAgent:
    def plan(self, issue: str, logs: list[str] | None = None) -> list[Task]:
        if logs is not None:
            logs.append("[Planner] Generated benchmark execution plan tasks.")
        return [
            Task(id=1, title="Design Architecture", priority="HIGH", owner="BackendEngineer", estimated_minutes=30),
            Task(id=2, title="Write Models & Services", priority="HIGH", owner="BackendEngineer", estimated_minutes=45),
            Task(id=3, title="Implement API Endpoints", priority="HIGH", owner="BackendEngineer", estimated_minutes=60),
            Task(id=4, title="Write Unit Tests", priority="MEDIUM", owner="TestingEngineer", estimated_minutes=30),
            Task(id=5, title="Create Documentation", priority="LOW", owner="DocumentationEngineer", estimated_minutes=15),
        ]


class MockBackendEngineer:
    def run(self, state: AgentState) -> AgentState:
        state.generated_files.append(
            GeneratedFile(path="src/main.py", status="CREATED", agent="BackendEngineer", task_id=1)
        )
        state.logs.append("[BackendEngineer] Created source file: src/main.py")
        state.status = "file_generated"
        return state


class MockTestingEngineer:
    def __init__(self, succeeds: bool = True) -> None:
        self.succeeds = succeeds

    def run(self, state: AgentState) -> AgentState:
        state.test_report = TestReport(
            success=self.succeeds,
            passed_count=8,
            failed_count=0 if self.succeeds else 2,
            output="Pytest execution log: all tests verified." if self.succeeds else "AssertionError in tests/test_api.py:L14",
        )
        state.logs.append(f"[TestingEngineer] Executed test suite. Success: {self.succeeds}")
        return state


class MockSecurityEngineer:
    def run(self, state: AgentState) -> AgentState:
        state.security_report = SecurityReport(
            score=94,
            findings=["Secure token validation checked."],
            risk_level="LOW",
        )
        state.logs.append("[SecurityEngineer] Security scan clean. Score: 94/100")
        return state


class MockReviewer:
    def __init__(self, score: int = 85, decision: str = "APPROVED") -> None:
        self.score = score
        self.decision = decision

    def run(self, state: AgentState) -> AgentState:
        state.review_report = ReviewReport(
            score=self.score,
            issues=[] if self.decision == "APPROVED" else ["Incomplete endpoint validation"],
            recommendations=["Verify typing annotations"],
            decision=self.decision,
        )
        state.logs.append(f"[Reviewer] Code review complete. Score: {self.score}/100. Decision: {self.decision}")
        return state


def run_benchmark(real: bool = False) -> None:
    print("=" * 70)
    print("  DEV PILOT AI — AUTOMATED AGENT EVALUATION FRAMEWORK (PHASE 12)")
    print("=" * 70)
    
    test_cases = [
        {"issue": "Build JWT Authentication REST endpoints", "succeeds": True, "reviewer_score": 88},
        {"issue": "Implement CRUD Items API with Redis Caching", "succeeds": True, "reviewer_score": 92},
        {"issue": "Create database user profile schemas", "succeeds": False, "reviewer_score": 70},  # triggers self-correction
        {"issue": "Configure docker-compose and environment setups", "succeeds": True, "reviewer_score": 85},
        {"issue": "Configure healthcheck ping endpoint", "succeeds": True, "reviewer_score": 95},
    ]

    results = []
    
    for idx, tc in enumerate(test_cases, 1):
        print(f"\n[TestCase {idx}/5] Evaluating issue: '{tc['issue']}'")
        
        # Instantiate workflow
        if real:
            # Live workflow (reads GEMINI_API_KEY from environment)
            workflow = PlanningWorkflow()
        else:
            # Mock workflow with deterministic parameters
            testing_eng = MockTestingEngineer(succeeds=tc["succeeds"])
            reviewer_eng = MockReviewer(score=tc["reviewer_score"], decision="APPROVED" if tc["reviewer_score"] >= 80 else "REJECTED")
            
            workflow = PlanningWorkflow(
                planner_agent=MockPlannerAgent(),
                backend_engineer_agent=MockBackendEngineer(),
                testing_engineer_agent=testing_eng,
                security_engineer_agent=MockSecurityEngineer(),
                reviewer_agent=reviewer_eng,
                documentation_engineer_agent=MagicMock(),
            )
            # Override doc engineer to return state
            workflow.documentation_engineer.run.side_effect = lambda state: state

        start_time = time.perf_counter()
        
        # Execute workflow
        state_data = workflow.run_full(tc["issue"])
        
        # Simulate human approval step
        status = get_field(state_data, "status")
        if status == "WAITING_FOR_APPROVAL":
            if isinstance(state_data, dict):
                state_data["approval_status"] = "APPROVED"
            else:
                state_data.approval_status = "APPROVED"
            state_data = workflow.resume_workflow(state_data)
            
        elapsed = time.perf_counter() - start_time
        
        # Safe extraction
        review_report = get_field(state_data, "review_report")
        security_report = get_field(state_data, "security_report")
        git_report = get_field(state_data, "git_report")
        tasks = get_field(state_data, "tasks", [])
        status = get_field(state_data, "status")
        retry_count = get_field(state_data, "retry_count", 0)
        
        review_score = get_field(review_report, "score", 100)
        security_score = get_field(security_report, "score", 100)
        pr_url = get_field(git_report, "pr_url", "None")
        
        results.append({
            "issue": tc["issue"],
            "status": status,
            "duration": elapsed,
            "tasks_count": len(tasks),
            "review_score": review_score,
            "security_score": security_score,
            "retries": retry_count,
            "pr_url": pr_url,
        })
        
        print(f" -> Completed in {elapsed:.2f}s | Tasks: {results[-1]['tasks_count']} | Review: {results[-1]['review_score']} | Security: {results[-1]['security_score']} | Retries: {results[-1]['retries']}")

    # Report Summary
    print("\n" + "=" * 70)
    print("                      EVALUATION SUMMARY REPORT")
    print("=" * 70)
    print(f"{'Issue Requirement':<42} | {'Time':<5} | {'Review':<6} | {'Sec':<4} | {'Retries':<7}")
    print("-" * 70)
    
    total_time = 0.0
    total_review = 0
    total_security = 0
    total_retries = 0
    successful_runs = 0
    
    for res in results:
        total_time += res["duration"]
        total_review += res["review_score"]
        total_security += res["security_score"]
        total_retries += res["retries"]
        if res["status"] == "completed":
            successful_runs += 1
            
        print(f"{res['issue'][:40]:<42} | {res['duration']:.2f}s | {res['review_score']:<6} | {res['security_score']:<4} | {res['retries']:<7}")
        
    avg_time = total_time / len(results)
    avg_review = total_review / len(results)
    avg_security = total_security / len(results)
    success_rate = (successful_runs / len(results)) * 100

    print("-" * 70)
    print(f"Success Rate:             {success_rate:.1f}% ({successful_runs}/{len(results)} completed)")
    print(f"Average Latency:          {avg_time:.2f} seconds")
    print(f"Average Code Quality:     {avg_review:.1f}/100")
    print(f"Average Security Score:   {avg_security:.1f}/100")
    print(f"Total Self-Corrections:   {total_retries} occurrences")
    print("=" * 70)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="DevPilot AI Evaluator Benchmark Tool")
    parser.add_argument("--real", action="store_true", help="Run with live Gemini API model calls")
    args = parser.parse_args()
    
    run_benchmark(real=args.real)
