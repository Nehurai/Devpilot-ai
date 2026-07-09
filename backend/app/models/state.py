from typing import List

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
