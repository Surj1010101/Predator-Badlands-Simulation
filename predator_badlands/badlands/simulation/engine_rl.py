from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto
from typing import Any, Optional, List, Dict, Tuple
import random

from badlands.config import SimulationConfig
from badlands.grid import ToroidalGrid, GridPosition, CellType
from badlands.agents.predators import Dek, Father, Brother, ClanMember, MoveDirection
from badlands.agents.synthetics import Thia
from badlands.agents.adversary import UltimateAdversary, WildlifeCreature, WildlifeKind, toroidal_manhattan_distance
from badlands.mechanics.clan import ClanSystem
from badlands.mechanics.survival import SurvivalSystem, Inventory, WeatherState, WeatherType

from badlands.learning.rl_dek_thia import (
    TeamMemory, DekRLController, ThiaRLController,
    DekActionId, ThiaActionId, ThiaSignal
)
from badlands.learning.qlearning import QLearningConfig
from badlands.learning.adversary_adaptation import AdversaryCounterLearner
from badlands.procedural.dynamics import DynamicWorld, DynamicWorldConfig


class ActionType(Enum):
    MOVE = auto()
    REST = auto()
    ATTACK = auto()
    PICKUP = auto()
    START_CARRY_THIA = auto()
    REPAIR_THIA = auto()
    THIA_RECON = auto()
    THIA_SUPPORT = auto()
    THIA_KNOWLEDGE = auto()
    NONE = auto()


@dataclass(frozen=True)
class AgentAction:
    action_type: ActionType
    direction: Optional[MoveDirection] = None
    target: Optional[Any] = None


@dataclass
class EpisodeTrace:
    survival_steps: int
    final_honour: int
    adversary_defeated: bool
    dek_alive: bool
    honour_over_time: List[int]


class SimulationEngine:
    def __init__(self, config: SimulationConfig) -> None:
        self.config = config
        w, h = self.config.grid_size
        self.grid = ToroidalGrid(width=w, height=h, seed=self.config.random_seed)
        self.rng = random.Random(self.config.random_seed)

        self.clan = ClanSystem()
        self.survival = SurvivalSystem(seed=self.config.random_seed)
        self.weather = WeatherState(weather_type=WeatherType.CLEAR, notes="")

        #dynamic runtime evolution
        self.dynamic_world = DynamicWorld(DynamicWorldConfig(), seed=self.config.random_seed)

        #learning
        self.team = TeamMemory()
        self.dek_rl = DekRLController(QLearningConfig(), seed=self.config.random_seed)
        self.thia_rl = ThiaRLController(QLearningConfig(), seed=self.config.random_seed)

        #adversary adaptation
        self.adv_adapt = AdversaryCounterLearner()

        #entities
        self.dek: Dek | None = None
        self.thia: Thia | None = None
        self.father: Father | None = None
        self.brother: Brother | None = None
        self.clan_members: List[ClanMember] = []
        self.adversary: UltimateAdversary | None = None
        self.wildlife: List[WildlifeCreature] = []

        self.dek_inventory = Inventory()
        self.thia_inventory = Inventory()

        self.step_count = 0
        self.honour_over_time: List[int] = []

        #for RL transitions
        self._prev_dek_state = None
        self._prev_dek_action = None
        self._prev_thia_state = None
        self._prev_thia_action = None
