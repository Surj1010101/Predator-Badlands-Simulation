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

    # -------------------------
    # Setup
    # -------------------------

    def initialise(self) -> None:
        self._spawn_environment()
        self._spawn_agents()

    def _spawn_environment(self) -> None:
        trap_count = max(5, (self.grid.width * self.grid.height) // 40)
        for _ in range(trap_count):
            pos = self.grid.random_empty_position()
            if pos is None:
                break
            self.grid.set_cell_type(pos, CellType.TRAP)

        self.survival.spawn_resources(self.grid, count=8)

        wildlife_count = max(10, (self.grid.width * self.grid.height) // 30)
        for i in range(wildlife_count):
            pos = self.grid.random_empty_position()
            if pos is None:
                break
            kind = self.rng.choice(list(WildlifeKind))
            w = WildlifeCreature(kind=kind, position=pos, name=f"Wildlife_{i}")
            self.wildlife.append(w)
            self.grid.place_occupant(pos, w)

    def _spawn_agents(self) -> None:
        dek_pos = self.grid.random_empty_position()
        if dek_pos is None:
            raise RuntimeError("No space for Dek.")
        self.dek = Dek(position=dek_pos)
        self.grid.place_occupant(dek_pos, self.dek)

        thia_pos = self._find_nearby_empty(dek_pos) or self.grid.random_empty_position()
        if thia_pos is None:
            raise RuntimeError("No space for Thia.")
        self.thia = Thia(position=thia_pos)
        self.grid.place_occupant(thia_pos, self.thia)

        father_pos = self._random_far_position(dek_pos, 8)
        self.father = Father(position=father_pos)
        self.grid.place_occupant(father_pos, self.father)

        brother_pos = self._random_far_position(dek_pos, 6)
        self.brother = Brother(position=brother_pos)
        self.grid.place_occupant(brother_pos, self.brother)

        self.clan_members = []
        for i in range(4):
            pos = self._random_far_position(dek_pos, 4)
            m = ClanMember(name=f"Clan_{i}", position=pos)
            self.clan_members.append(m)
            self.grid.place_occupant(pos, m)

        adv_pos = self._random_far_position(dek_pos, 10)
        self.adversary = UltimateAdversary(position=adv_pos, home_position=adv_pos)
        self.grid.place_occupant(adv_pos, self.adversary)


    # Main loop
    def run_episode(self) -> EpisodeTrace:
        self.initialise()
        assert self.dek and self.thia and self.adversary

        self.honour_over_time = [self.dek.stats.honour]

        for _ in range(self.config.max_steps):
            self.step_count += 1
            ended = self.step()
            self.honour_over_time.append(self.dek.stats.honour)
            if ended:
                break

        return EpisodeTrace(
            survival_steps=self.step_count,
            final_honour=self.dek.stats.honour,
            adversary_defeated=(not self.adversary.is_alive),
            dek_alive=self.dek.is_alive,
            honour_over_time=self.honour_over_time[:],
        )

    def step(self) -> bool:
        assert self.dek and self.thia and self.adversary

        #(H)runtime procedural changes
        if self.config.enable_dynamic_world:
            self.dynamic_world.step_update(self.grid, self.step_count, self.weather, self.adversary)

        #(E)trials + honour dynamics
        self.clan.assign_trial_if_none(self.dek)

        #build contexts/observations
        dek_ctx = self._dek_context()
        thia_ctx = self._thia_context()

        #RLchooses actions
        dek_state = self.dek_rl.discretise_state(self.grid, self.team, dek_ctx)
        dek_actions = self.dek_rl.available_actions(dek_ctx)
        dek_action_id = self.dek_rl.choose(dek_state, dek_actions)

        thia_state = self.thia_rl.discretise_state(self.grid, thia_ctx)
        thia_actions = self.thia_rl.available_actions(thia_ctx)
        thia_action_id = self.thia_rl.choose(thia_state, thia_actions)

        #convert action ids -> engine actions
        dek_action = self._decode_dek_action(dek_action_id)
        thia_action = self._decode_thia_action(thia_action_id)

        #apply actions
        prev_honour = self.dek.stats.honour
        prev_health = self.dek.stats.health

        self._apply_action_dek(dek_action)
        self._apply_action_thia(thia_action)

        #Environment + adversary phase (D)
        self._environment_phase()

        #Honour progression per step (E)
        self.clan.record_survival_step(self.dek)

        # (H)adversary counter-learning
        if self.config.enable_adversary_adaptation:
            self.adv_adapt.observe_dek(
                move_dir=dek_action.direction if dek_action.action_type == ActionType.MOVE else None,
                rested=(dek_action.action_type == ActionType.REST),
                carrying_thia=self.dek.carrying_thia,
            )
            self.adv_adapt.apply(self.grid, self.adversary)

        # Reward shaping (reinforcement-based online learning)
        reward_dek = self._reward_dek(prev_honour, prev_health)
        reward_thia = self._reward_thia(prev_honour)

        # Next state for learning update
        dek_ctx2 = self._dek_context()
        thia_ctx2 = self._thia_context()
        dek_state2 = self.dek_rl.discretise_state(self.grid, self.team, dek_ctx2)
        thia_state2 = self.thia_rl.discretise_state(self.grid, thia_ctx2)
        dek_actions2 = self.dek_rl.available_actions(dek_ctx2)
        thia_actions2 = self.thia_rl.available_actions(thia_ctx2)

        if self.config.enable_online_learning:
            self.dek_rl.learn(dek_state, dek_action_id, reward_dek, dek_state2, dek_actions2)
            self.thia_rl.learn(thia_state, thia_action_id, reward_thia, thia_state2, thia_actions2)

        #end conditions
        if not self.dek.is_alive:
            return True
        if not self.adversary.is_alive:
            self.dek.gain_honour(20)
            return True
        return False
