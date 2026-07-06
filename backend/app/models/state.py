from typing import List

from pydantic import BaseModel, Field

from app.models.task import Task


class AgentState(BaseModel):
    issue: str
    tasks: List[Task] = Field(default_factory=list)
    current_agent: str = ""
    completed_tasks: List[int] = Field(default_factory=list)
    generated_files: List[str] = Field(default_factory=list)
    logs: List[str] = Field(default_factory=list)
    status: str = "CREATED"
