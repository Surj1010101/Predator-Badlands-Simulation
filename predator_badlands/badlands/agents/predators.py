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



    #state helper
    def to_state(self) -> AgentState:
        """Returns a snapshot of this predator's current state."""
        return AgentState(
            name=self.name,
            health=self.stats.health,
            stamina=self.stats.stamina,
            honour=self.stats.honour,
            position=self.position,
        )

    @property
    def is_alive(self) -> bool:
        return self.stats.health > 0


    #honour
    def gain_honour(self, amount: int) -> None:
        """Increase honour."""
        self.stats.honour += max(0, amount)

    def lose_honour(self, amount: int) -> None:
        """Decrease honour."""
        self.stats.honour -= max(0, amount)

    def _spend_stamina(self, amount: int) -> bool:
        """
        Attempt to spend stamina.Returns True on pass,False if not enough.
        """
        if amount <= 0:
            return True
        if self.stats.stamina < amount:
            return False
        self.stats.stamina -= amount
        return True

    def take_damage(self, amount: int) -> None:
        """
        Apply damage to the Predator. Health cannot go below 0.
        """
        self.stats.health = max(0, self.stats.health - max(0, amount))

    def heal(self, amount: int) -> None:
        """
        Heal some health (by, trophies, rest, or equipment).
        """
        new_health = self.stats.health + max(0, amount)
        self.stats.health = min(self.stats.max_health, new_health)

    def restore_stamina(self, amount: int) -> None:
        """
        Stamina goes back up when the agent rests or uses a resource.
        """
        new_stamina = self.stats.stamina + max(0, amount)
        self.stats.stamina = min(self.stats.max_stamina, new_stamina)







