from abc import ABC, abstractmethod

from app.models.state import AgentState


class BaseAgent(ABC):
    def __init__(self, name: str, description: str) -> None:
        self.name = name
        self.description = description

    @abstractmethod
    def run(self, state: AgentState) -> AgentState:
        """Every agent must implement this contract."""
        raise NotImplementedError
