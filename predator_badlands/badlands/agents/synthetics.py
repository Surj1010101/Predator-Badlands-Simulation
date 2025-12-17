from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto
from typing import Any, Optional, Dict, List, Tuple

from badlands.agents.base import BaseAgent, AgentState
from badlands.grid import GridPosition, ToroidalGrid, CellType


class SyntheticObjective(Enum):
    """
    High-level goals for synthetics (Thia) in the Badlands simulation.
    These objectives let you model others oppose or support Thia.
    """
    SUPPORT_DEK = auto()
    PROTECT_THIA = auto()
    CAPTURE_THIA = auto()
    ELIMINATE_PREDATORS = auto()
    SURVIVE = auto()



@dataclass
class SyntheticStats:
    """
    Core attributes for Synthetic.

    We treat 'energy' as their stamina equivalent.
    """
    max_health: int = 100
    max_energy: int = 100
    health: int = 100
    energy: int = 100
    functional: bool = True


@dataclass
class ReconReport:
    """
    Result of information gathered.

    Each entry: (position, cell_type)
    """
    scanned: List[Tuple[GridPosition, CellType]]
    notes: List[str]


class SyntheticAndroid(BaseAgent):
    """
    Base class for Weyland Yutani synthetics.

    - Uses energy (not stamina).
    - Some synthetics may not be able to move on their own.
    """

    BASE_RECON_COST: int = 3
    BASE_KNOWLEDGE_COST: int = 2
    BASE_SUPPORT_COST: int = 4
    BASE_MOVE_COST: int = 1

    def __init__(
        self,
        name: str,
        position: GridPosition,
        objective: SyntheticObjective = SyntheticObjective.SURVIVE,
    ) -> None:
        super().__init__(name=name, position=position)
        self.stats = SyntheticStats()
        self.objective = objective

        # Movement
        self.can_move_independently: bool = True
        self.supported_by: Optional[str] = None

