from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto
from typing import Any, Optional, List, Dict, Iterable, Tuple
import random

from badlands.config import SimulationConfig
from badlands.grid import ToroidalGrid, GridPosition, CellType
from badlands.agents.predators import Dek, Father, Brother, ClanMember, MoveDirection
from badlands.agents.synthetics import Thia
from badlands.agents.adversary import UltimateAdversary, WildlifeCreature, WildlifeKind, toroidal_manhattan_distance
from badlands.mechanics.clan import ClanSystem
from badlands.mechanics.survival import SurvivalSystem, Inventory, WeatherState, WeatherType


class ActionType(Enum):
    MOVE = auto()
    REST = auto()
    ATTACK = auto()
    PICKUP = auto()
    START_CARRY_THIA = auto()
    STOP_CARRY_THIA = auto()
    REPAIR_THIA = auto()
    NONE = auto()


@dataclass(frozen=True)
class AgentAction:
    """
    A simple action representation.
    """
    action_type: ActionType
    direction: Optional[MoveDirection] = None
    target: Optional[Any] = None


@dataclass
class SimulationResult:
    won: bool
    steps: int
    dek_alive: bool
    adversary_defeated: bool
    final_honour: int
    notes: str = ""


class SimulationEngine:
    """
    Simulation Dynamics
    """

    def __init__(self, config: SimulationConfig) -> None:
        self.config = config
        w, h = self.config.grid_size
        self.grid = ToroidalGrid(width=w, height=h, seed=self.config.random_seed)
        self.rng = random.Random(self.config.random_seed)

        #mechanics
        self.clan = ClanSystem()
        self.survival = SurvivalSystem(seed=self.config.random_seed)
        self.weather = WeatherState(weather_type=WeatherType.CLEAR, notes="")

        #agents
        self.dek: Optional[Dek] = None
        self.thia: Optional[Thia] = None
        self.father: Optional[Father] = None
        self.brother: Optional[Brother] = None
        self.clan_members: List[ClanMember] = []

        self.adversary: Optional[UltimateAdversary] = None
        self.wildlife: List[WildlifeCreature] = []

        #inventories(rare resources)
        self.dek_inventory = Inventory()
        self.thia_inventory = Inventory()

        #Bookkeeping
        self.step_count: int = 0
        self._initialised: bool = False

    # Public API

    def initialise(self) -> None:
        """
        Setting up the world and making sure that Dek meets Thia soon after start.
        """
        self._spawn_environment()
        self._spawn_agents()
        self._initialised = True

    def run(self) -> SimulationResult:
        if not self._initialised:
            self.initialise()

        for _ in range(self.config.max_steps):
            result = self.step()
            if result is not None:
                return result

        #ifmax steps reached,evaluate end state
        final_honour = self.dek.stats.honour if self.dek is not None else 0
        return SimulationResult(
            won=False,
            steps=self.step_count,
            dek_alive=self.dek.is_alive if self.dek else False,
            adversary_defeated=(self.adversary is not None and not self.adversary.is_alive),
            final_honour=final_honour,
            notes="Max steps reached.",
        )

    def step(self) -> Optional[SimulationResult]:
        """
        Perform one simulation step.
        Returns SimulationResult if simulation ends on this step or else None.
        """
        self.step_count += 1

        assert self.dek is not None
        assert self.thia is not None
        assert self.adversary is not None

        # 1)clan assigns trials social mechanics if needed
        self.clan.assign_trial_if_none(self.dek)

        # 2) Agents choose actions (Dek, Thia, Father, Brother, Clan members)
        dek_action = self._choose_action_dek()
        thia_action = self._choose_action_thia()

        #Father/Brother/Clan:patrol/pursuit
        father_action = self._choose_action_father() if self.father else AgentAction(ActionType.NONE)
        brother_action = self._choose_action_brother() if self.brother else AgentAction(ActionType.NONE)
        clan_actions = [self._choose_action_clan(m) for m in self.clan_members]

        # 3)Apply agent actions
        self._apply_action(self.dek, dek_action)
        self._apply_action(self.thia, thia_action)

        if self.father:
            self._apply_action(self.father, father_action)
        if self.brother:
            self._apply_action(self.brother, brother_action)
        for m, act in zip(self.clan_members, clan_actions):
            self._apply_action(m, act)

        # 4) Environment acts (wildlife + adversary + hazards)
        self._environment_phase()

        # 5)Honor updates each step (survival tick)
        self.clan.record_survival_step(self.dek)

        # 6)Check win or lose conditions
        if not self.dek.is_alive:
            return SimulationResult(
                won=False,
                steps=self.step_count,
                dek_alive=False,
                adversary_defeated=not self.adversary.is_alive,
                final_honour=self.dek.stats.honour,
                notes="Dek died.",
            )

        if not self.adversary.is_alive:
            # Big honor bump for defeating the ultimate adversary
            self.dek.gain_honour(20)
            return SimulationResult(
                won=True,
                steps=self.step_count,
                dek_alive=True,
                adversary_defeated=True,
                final_honour=self.dek.stats.honour,
                notes="Ultimate adversary defeated.",
            )

        return None

