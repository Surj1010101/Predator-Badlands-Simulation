from__future__import annotations
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

from badlands.grid import GridPosition

@dataclass
class AgentState:
    """
    small snapshot of an agents public state.

    This can be visualised or passed into learning.
    """
    name: str
    health: int
    stamina: int
    honour: int
    position: GridPosition

class BaseAgent(ABC):
    """
    abstract base class for all agents in the Badlands simulation.
    """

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
        """
        extra hook called at the end of a simulation step.
        Subclasses can override if they need cooldowns,regen.
        """
        return


