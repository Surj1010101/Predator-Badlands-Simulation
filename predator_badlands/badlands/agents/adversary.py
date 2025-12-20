from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Any, Dict, Iterable, List, Optional, Tuple

from badlands.agents.base import BaseAgent, AgentState
from badlands.grid import CellType, GridPosition, ToroidalGrid


#wrap aware distance
def toroidal_manhattan_distance(grid: ToroidalGrid, a: GridPosition, b: GridPosition) -> int:
    """
    Toroidal Manhattan distance on a width x height grid.
    """
    dx = abs(a.x - b.x)
    dy = abs(a.y - b.y)
    dx = min(dx, grid.width - dx)
    dy = min(dy, grid.height - dy)
    return dx + dy

#threat/encounter events
class ThreatType(Enum):
    TERRITORY_WARNING = auto()
    ADVERSARY_ATTACK = auto()
    WILDLIFE_ATTACK = auto()
    RESOURCE_DEGRADED = auto()


@dataclass
class ThreatEvent:
    """
    A,event structure the SimulationEngine can log and apply.
    """
    threat_type: ThreatType
    source_name: str
    target_name: Optional[str]
    position: GridPosition
    damage: int = 0
    notes: str = ""



#smaller creatures/wildlife
class WildlifeKind(Enum):
    """
    (going to exapand later).
    """
    STALKER = auto()
    SCAVENGER = auto()
    BRUTE = auto()


@dataclass
class WildlifeStats:
    max_health: int = 40
    health: int = 40
    attack_damage: int = 6
    aggression_radius: int = 1
    movement_energy: int = 1
    resource_damage: int = 1



