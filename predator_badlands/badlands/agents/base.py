from __future__ import annotations
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

from ..grid import GridPosition

@dataclass
class AgentState:
    """Snapshot of an agent's public, normal state."""
    name: str
    health: int
    stamina: int
    honour: int
    position: GridPosition

class BaseAgent(ABC):
    """Abstract base class for all agents in the Badlands simulation."""

    def __init__(self, name: str, position: GridPosition) -> None:
        self.name = name
        self.position = position

    @abstractmethod
    def to_state(self) -> AgentState:
        """
        Converts the agent to an AgentState snapshot.
        """
        raise NotImplementedError

    def on_step_end(self, world_state: Any) -> None:
        """Optional hook executed after each simulation tick."""
        return
