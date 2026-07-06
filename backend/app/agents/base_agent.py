from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict

from app.models.state import AgentState


class BaseAgent(ABC):
    name: str = "base"
    description: str = "Base agent"
    goal: str = ""

    def __init__(self) -> None:
        self.memory: list[Dict[str, Any]] = []

    @abstractmethod
    def run(self, state: AgentState) -> AgentState:
        raise NotImplementedError
