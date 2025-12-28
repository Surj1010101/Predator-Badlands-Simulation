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



#hazard types
class HazardType(Enum):
    TRAP = auto()
    HOSTILE_TERRAIN = auto()
    WEATHER = auto()


@dataclass(frozen=True)
class HazardEffect:
    """
    A hazard effect that costs stamina and energy and/or deals damage.
    engine applies it by SurvivalSystem.apply_hazard_effect().
    """
    hazard_type: HazardType
    stamina_or_energy_cost: int = 0
    damage: int = 0
    notes: str = ""


class WeatherType(Enum):
    """
    global weather state affecting survival costs.
    """
    CLEAR = auto()
    ACID_RAIN = auto()
    SANDSTORM = auto()
    EXTREME_COLD = auto()


@dataclass
class WeatherState:
    """
    Global weather affecting movement and survival.
    engine sets the current weather each step/run.
    """
    weather_type: WeatherType = WeatherType.CLEAR
    extra_move_cost: int = 0          #stamina/energy added to movement
    periodic_damage: int = 0          #damage per step for exposed agents
    notes: str = ""
