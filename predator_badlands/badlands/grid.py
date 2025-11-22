from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Iterable, Optional, Any, Dict, List
import random

class CellType(Enum):
    """Types of contents that appear in grid cell on Kalisk.

    Attributes:
    -EMPTY: empty terrain (desert, canyon, rock)
    -WILDLIFE: monster creatures/wildlife
    -PREDATOR: clan members (Dek,father,brother and others)
    - SYNTHETIC: Thia or other Weyland-Yutani units
    - ADVERSARY: ultimate boss creature
    - TRAP: traps/hostile terrain
    - RESOURCE: items, repair parts, weapons, etc.
    - TELEPORT: optional teleportation zones
    """

    EMPTY = auto()
    WILDLIFE = auto()
    PREDATOR = auto()
    SYNTHETIC = auto()
    ADVERSARY = auto()
    TRAP = auto()
    RESOURCE = auto()
    TELEPORT = auto()

@dataclass(frozen=True)
class GridPosition:
    """
    Immutable position in the 2D grid.

    Coordinates are based  0-based.
    - x: column index in [0, width -1]
    - y: row index in [0, height -1]
    """
    x: int
    y: int

@dataclass
class GridCell:
    """
    A single cell in the grid.

    It stores:
    -position: where it is on Kalisk
    -cell_type: content type
    -occupant: actual objects/agents currently in the cell

    'occupant' stays generic to allow simulation engine to attach references to Dek, Thia, wildlife, resources, and other stuff.
    -
    """
    position: GridPosition
    cell_type: CellType = CellType.EMPTY
    occupants: List[Any] = field(default_factory=list)

    def is_empty(self) -> bool:
        """
        A cell is considered empty if it has EMPTY type and no occupants.
        """
        return self.cell_type == CellType.EMPTY and not self.occupants


class ToroidalGrid:
    """
    2D toroidal grid representing Kalisk terrain.

    - Interanally uses a 2D list of GridCell for O(1) access.
    - Edges wrap:
        * moving left of x=0 appears at x=width-1
        * moving right of x=width-1 appears at x=0
        * similarly for y (top <-> bottom)
    - optional teleportation zones: certain positions can instantly move agents to linked destinations.
    """

    def __init__(self, width: int, height: int, seed: Optional[int] = None) -> None:
        if width <= 0 or height <= 0:
            raise ValueError("Grid dimensions must be positive integers.")
        self.width = width
        self.height = height


        self._rng = random.Random(seed)

        # 2D list objects[x][y]
        self._cells: List[List[GridCell]] = [
            [
                GridCell(position=GridPosition(x=x, y=y))
                for y in range(self.height)
            ]
            for x in range(self.width)
        ]

        self._teleport_links: Dict[GridPosition, GridPosition] = {}







