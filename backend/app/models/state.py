from typing import List, Optional
from pydantic import BaseModel, Field
from app.models.context import AgentContext
from app.models.task import Task


class TimelineEvent(BaseModel):
    agent: str
    status: str
    started_at: str
    ended_at: str
    duration_ms: int


class GeneratedFile(BaseModel):
    path: str
    status: str = "CREATED"
    agent: str = "BackendEngineer"
    task_id: int | None = None


class SecurityReport(BaseModel):
    score: int = 100
    findings: List[str] = Field(default_factory=list)
    risk_level: str = "LOW"


class ReviewReport(BaseModel):
    score: int = 100
    issues: List[str] = Field(default_factory=list)
    recommendations: List[str] = Field(default_factory=list)
    decision: str = "APPROVED"  # APPROVED | REJECTED


class TestReport(BaseModel):
    success: bool = True
    passed_count: int = 0
    failed_count: int = 0
    output: str = ""


class GitReport(BaseModel):
    branch: str = ""
    commit_sha: str = ""
    commit_message: str = ""
    pr_url: str = ""
    pr_title: str = ""
    pr_body: str = ""


class AgentState(BaseModel):
    issue: str
    context: AgentContext = Field(default_factory=AgentContext)
    tasks: List[Task] = Field(default_factory=list)
    current_agent: str = ""
    next_agent: str = ""
    completed_tasks: List[int] = Field(default_factory=list)
    generated_files: List[GeneratedFile] = Field(default_factory=list)
    logs: List[str] = Field(default_factory=list)
    timeline: List[TimelineEvent] = Field(default_factory=list)
    status: str = "CREATED"

    # Reports from agents
    security_report: Optional[SecurityReport] = None
    review_report: Optional[ReviewReport] = None
    test_report: Optional[TestReport] = None
    git_report: Optional[GitReport] = None

    # Human-in-the-loop gate
    approval_status: str = "PENDING"   # PENDING | APPROVED | REJECTED
    approval_feedback: str = ""

    # Memory / retry
    retry_count: int = 0
    memory_profile: dict = Field(default_factory=dict)

    # DAG parallel tracking: set of node names currently done
    dag_completed: List[str] = Field(default_factory=list)
