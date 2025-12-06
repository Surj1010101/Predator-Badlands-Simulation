from __future__ import annotations
from dataclasses import dataclass
from enum import Enum,auto
from typing import Optional, Any, TYPE_CHECKING

from badlands.agents.base import BaseAgent, AgentState
from badlands.grid import GridPosition, ToroidalGrid

if TYPE_CHECKING:
    from badlands.agents.synthetics import Thia
    #this is to avoid runtime issues if thia is not implemnt yet.



class MoveDirection(Enum):
    """Movement directions to adjacent cells on the grid."""
    UP = auto()
    DOWN = auto()
    LEFT = auto()
    RIGHT = auto()
    STAY = auto()

@dataclass
class PredatorStats:
    """Core attributes for predator agents."""
    max_health: int = 100
    max_stamina: int = 100
    health: int = 100
    stamina: int = 100
    honour: int = 0

class PredatorAgent(BaseAgent):
    """Base class for predator clan members in the Badlands simulation.
    has health, stamina, honour attributes and can move on the grid."""

    BASE_MOVE_COST: int = 1
    CARRY_THIA_EXTRA_MOVE_COST: int = 1
    ATTACK_COST: int = 5
    START_CARRY_COST: int = 2
    #stamina costs changing it laater

    def __init__(self, name: str, position: GridPosition) -> None:
        super().__init__(name=name, position=position)
        self.stats = PredatorStats()

        self.carrying_thia: bool = False
        self.carried_thia: Optional["Thia"] = None
        #this is carrying Thia or another clan member



    #state helper do this tmmr
