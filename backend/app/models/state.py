from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field


class Task(BaseModel):
    id: int
    title: str
    priority: str = "Medium"
    status: str = "pending"


class AgentState(BaseModel):
    issue: str = ""
    tasks: List[Task] = Field(default_factory=list)
    current_agent: str = "Manager"
    completed_tasks: List[Task] = Field(default_factory=list)
    status: str = "created"
    next_agent: Optional[str] = "Planner"
    activity_feed: List[str] = Field(default_factory=list)
