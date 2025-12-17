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


