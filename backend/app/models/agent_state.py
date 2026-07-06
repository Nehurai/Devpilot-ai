from pydantic import BaseModel
from typing import List, Optional


class TaskItem(BaseModel):
    id: int
    title: str
    priority: str
    status: str = "pending"


class AgentState(BaseModel):
    issue: str
    tasks: List[TaskItem] = []
    current_agent: str = "Manager"
    completed_tasks: List[TaskItem] = []
    status: str = "planning"
    next_agent: Optional[str] = "BackendEngineer"
