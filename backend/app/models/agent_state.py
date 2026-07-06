from pydantic import BaseModel
from typing import List, Optional


class AgentState(BaseModel):
    issue: str
    tasks: List[str] = []
    current_agent: str = "Planner"
    status: str = "planning"
    next_agent: Optional[str] = "BackendEngineer"
