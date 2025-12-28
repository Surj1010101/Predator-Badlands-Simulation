from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Any, Dict, List, Optional, Protocol, Tuple

import random

from badlands.grid import ToroidalGrid, GridPosition, CellType



#protocols(duck typing contracts) so this works with Predator +Thia


class HasPosition(Protocol):
    name: str
    position: GridPosition


class HasHealth(Protocol):
    def take_damage(self, amount: int) -> None: ...


class HasStamina(Protocol):
    #predatorAgent has _spend_stamina, also expose spend_stamina().
    def _spend_stamina(self, amount: int) -> bool: ...
    def restore_stamina(self, amount: int) -> None: ...


class HasEnergy(Protocol):
    # SyntheticAndroid has _spend_energy.
    def _spend_energy(self, amount: int) -> bool: ...
    def restore_energy(self, amount: int) -> None: ...
