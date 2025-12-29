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

        #Dynamic runtime evolution
        self.dynamic_world = DynamicWorld(DynamicWorldConfig(), seed=self.config.random_seed)

        #Learning
        self.team = TeamMemory()
        self.dek_rl = DekRLController(QLearningConfig(), seed=self.config.random_seed)
        self.thia_rl = ThiaRLController(QLearningConfig(), seed=self.config.random_seed)

        #Adversary adaptation
        self.adv_adapt = AdversaryCounterLearner()

        #Entities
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

        # for RL transitions
        self._prev_dek_state = None
        self._prev_dek_action = None
        self._prev_thia_state = None
        self._prev_thia_action = None

    # Setup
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

        #runtime procedural changes
        if self.config.enable_dynamic_world:
            self.dynamic_world.step_update(self.grid, self.step_count, self.weather, self.adversary)

        #trials +honour dynamics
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

        #convert action ids to engine actions
        dek_action = self._decode_dek_action(dek_action_id)
        thia_action = self._decode_thia_action(thia_action_id)

        #apply actions
        prev_honour = self.dek.stats.honour
        prev_health = self.dek.stats.health

        self._apply_action_dek(dek_action)
        self._apply_action_thia(thia_action)

        #environment +adversary phase
        self._environment_phase()

        #Honour progression per step
        self.clan.record_survival_step(self.dek)

        #adversary counter-learning
        if self.config.enable_adversary_adaptation:
            self.adv_adapt.observe_dek(
                move_dir=dek_action.direction if dek_action.action_type == ActionType.MOVE else None,
                rested=(dek_action.action_type == ActionType.REST),
                carrying_thia=self.dek.carrying_thia,
            )
            self.adv_adapt.apply(self.grid, self.adversary)

        #reward shaping
        reward_dek = self._reward_dek(prev_honour, prev_health)
        reward_thia = self._reward_thia(prev_honour)

        #next state for learning update
        dek_ctx2 = self._dek_context()
        thia_ctx2 = self._thia_context()
        dek_state2 = self.dek_rl.discretise_state(self.grid, self.team, dek_ctx2)
        thia_state2 = self.thia_rl.discretise_state(self.grid, thia_ctx2)
        dek_actions2 = self.dek_rl.available_actions(dek_ctx2)
        thia_actions2 = self.thia_rl.available_actions(thia_ctx2)

        if self.config.enable_online_learning:
            self.dek_rl.learn(dek_state, dek_action_id, reward_dek, dek_state2, dek_actions2)
            self.thia_rl.learn(thia_state, thia_action_id, reward_thia, thia_state2, thia_actions2)

        # End conditions
        if not self.dek.is_alive:
            return True
        if not self.adversary.is_alive:
            self.dek.gain_honour(20)
            return True
        return False

    #context +reward
    def _dek_context(self) -> Dict[str, Any]:
        assert self.dek and self.thia and self.adversary
        traps_near = self._count_type_in_radius(self.dek.position, CellType.TRAP, radius=1)
        dist_adv = toroidal_manhattan_distance(self.grid, self.dek.position, self.adversary.position)
        on_resource = self.grid.get_cell(self.dek.position).cell_type == CellType.RESOURCE
        can_attack = dist_adv <= 1 or self._adjacent_wildlife() is not None
        can_start_carry = (not self.dek.carrying_thia) and toroidal_manhattan_distance(self.grid, self.dek.position, self.thia.position) <= 1
        can_repair_thia = False  #enable when adding inventory checks
        return {
            "position": self.dek.position,
            "health": self.dek.stats.health,
            "stamina": self.dek.stats.stamina,
            "carrying_thia": self.dek.carrying_thia,
            "dist_to_adversary": dist_adv,
            "traps_near": traps_near,
            "on_resource": on_resource,
            "can_attack": can_attack,
            "can_start_carry": can_start_carry,
            "can_repair_thia": can_repair_thia,
        }

    def _thia_context(self) -> Dict[str, Any]:
        assert self.thia and self.adversary
        traps_near = self._count_type_in_radius(self.thia.position, CellType.TRAP, radius=2)
        dist_adv = toroidal_manhattan_distance(self.grid, self.thia.position, self.adversary.position)
        return {
            "position": self.thia.position,
            "energy": self.thia.stats.energy,
            "supported": self.thia.supported_by is not None,
            "dist_to_adversary": dist_adv,
            "traps_near": traps_near,
            "can_recon": self.thia.is_functional,
        }

    def _reward_dek(self, prev_honour: int, prev_health: int) -> float:
        assert self.dek and self.adversary
        r = 0.0
        # survive
        r += 0.5
        #honor gain helps
        r += 0.05 * (self.dek.stats.honour - prev_honour)
        #health loss penalty
        r -= 0.2 * max(0, prev_health - self.dek.stats.health)
        #big rewards
        if not self.dek.is_alive:
            r -= 30.0
        if not self.adversary.is_alive:
            r += 50.0
        return r

    def _reward_thia(self, prev_honour: int) -> float:
        assert self.dek and self.thia and self.adversary
        r = 0.0
        #thia's reward encourages helping Dek succeed
        r += 0.05 * (self.dek.stats.honour - prev_honour)
        if not self.dek.is_alive:
            r -= 10.0
        if not self.adversary.is_alive:
            r += 15.0
        return r

    #decode RL action ids
    def _decode_dek_action(self, a: int) -> AgentAction:
        assert self.dek and self.thia and self.adversary
        if a == DekActionId.MOVE_UP.value:
            return AgentAction(ActionType.MOVE, direction=MoveDirection.UP)
        if a == DekActionId.MOVE_DOWN.value:
            return AgentAction(ActionType.MOVE, direction=MoveDirection.DOWN)
        if a == DekActionId.MOVE_LEFT.value:
            return AgentAction(ActionType.MOVE, direction=MoveDirection.LEFT)
        if a == DekActionId.MOVE_RIGHT.value:
            return AgentAction(ActionType.MOVE, direction=MoveDirection.RIGHT)
        if a == DekActionId.REST.value:
            return AgentAction(ActionType.REST)
        if a == DekActionId.ATTACK.value:
            # prefer adversary if adjacent else adjacent wildlife
            target = self.adversary if toroidal_manhattan_distance(self.grid, self.dek.position, self.adversary.position) <= 1 else self._adjacent_wildlife()
            return AgentAction(ActionType.ATTACK, target=target)
        if a == DekActionId.PICKUP.value:
            return AgentAction(ActionType.PICKUP)
        if a == DekActionId.START_CARRY_THIA.value:
            return AgentAction(ActionType.START_CARRY_THIA, target=self.thia)
        if a == DekActionId.REPAIR_THIA.value:
            return AgentAction(ActionType.REPAIR_THIA, target=self.thia)
        return AgentAction(ActionType.NONE)

    def _decode_thia_action(self, a: int) -> AgentAction:
        if a == ThiaActionId.RECON.value:
            return AgentAction(ActionType.THIA_RECON)
        if a == ThiaActionId.SUPPORT.value:
            return AgentAction(ActionType.THIA_SUPPORT)
        if a == ThiaActionId.KNOWLEDGE.value:
            return AgentAction(ActionType.THIA_KNOWLEDGE)
        if a == ThiaActionId.REST.value:
            return AgentAction(ActionType.REST)
        return AgentAction(ActionType.NONE)

    #Apply actions
    def _apply_action_dek(self, action: AgentAction) -> None:
        assert self.dek and self.thia

        if action.action_type == ActionType.MOVE and action.direction is not None:
            old = self.dek.position
            ok = self.dek.move(self.grid, action.direction)
            if ok:
                self._move_occupant(self.dek, old, self.dek.position)
                self._on_enter_cell(self.dek)

        elif action.action_type == ActionType.REST:
            self.dek.restore_stamina(6)

        elif action.action_type == ActionType.PICKUP:
            self.survival.pickup_resources(self.grid, self.dek.position, self.dek_inventory)

        elif action.action_type == ActionType.START_CARRY_THIA and isinstance(action.target, Thia):
            if self.dek.start_carrying_thia(action.target):
                action.target.set_supported_by(self.dek.name)

        elif action.action_type == ActionType.REPAIR_THIA:
            self.survival.repair_thia(self.thia, self.dek_inventory)

        elif action.action_type == ActionType.ATTACK and action.target is not None:
            self._resolve_attack(self.dek, action.target)

    def _apply_action_thia(self, action: AgentAction) -> None:
        assert self.thia and self.adversary

        if action.action_type == ActionType.THIA_RECON:
            self.team.thia_signal = ThiaSignal.RECON
            report = self.thia.recon(self.grid, radius=2)
            #risk map:traps/resources/wildlife
            for pos, ctype in report.scanned:
                if ctype == CellType.TRAP:
                    self.team.risk_map[pos] = self.team.risk_map.get(pos, 0.0) + 2.0
                elif ctype == CellType.WILDLIFE:
                    self.team.risk_map[pos] = self.team.risk_map.get(pos, 0.0) + 1.0

        elif action.action_type == ActionType.THIA_KNOWLEDGE:
            self.team.thia_signal = ThiaSignal.KNOWLEDGE
            self.thia.provide_knowledge(self.grid, suspected_adversary=self.adversary.position)

        elif action.action_type == ActionType.THIA_SUPPORT:
            self.team.thia_signal = ThiaSignal.SUPPORT
            #effect is applied in combat as a bonus

        elif action.action_type == ActionType.REST:
            self.team.thia_signal = ThiaSignal.REST
            self.thia.restore_energy(6)

        else:
            self.team.thia_signal = ThiaSignal.NONE


    #Combat + environment


    def _resolve_attack(self, attacker: Any, target: Any) -> None:
        bonus = 0
        if self.team.thia_signal == ThiaSignal.SUPPORT and self.thia and self.thia.is_functional:
            if toroidal_manhattan_distance(self.grid, self.thia.position, getattr(target, "position", self.thia.position)) <= 3:
                support = self.thia.support_combat_indirectly()
                if support.get("ok"):
                    bonus = int(support.get("damage_bonus", 0))

        if hasattr(attacker, "attack"):
            attacker.attack(target, damage=10 + bonus)

        if isinstance(target, WildlifeCreature) and not target.is_alive:
            self.clan.record_successful_hunt(self.dek)
            self.dek.collect_trophy(honour_gain=2, stamina_gain=3)

    def _environment_phase(self) -> None:
        assert self.dek and self.thia and self.adversary

        #wildlife move/attack
        for w in [x for x in self.wildlife if x.is_alive]:
            old = w.position
            nbs = list(self.grid.neighbours(w.position))
            if nbs:
                w.position = nbs[self.rng.randrange(len(nbs))]
                self._move_occupant(w, old, w.position)

            evt = w.maybe_attack(self.grid, agents=self._all_agents())
            if evt and evt.damage > 0:
                target = self._find_agent_by_name(evt.target_name)
                if target is not None and hasattr(target, "take_damage"):
                    target.take_damage(evt.damage)

        #adversary patrol + attacks
        old_adv = self.adversary.position
        new_adv = self.adversary.decide_patrol_move(self.grid)
        if new_adv != old_adv:
            self.adversary.position = new_adv
            self._move_occupant(self.adversary, old_adv, new_adv)

        for evt in self.adversary.observe_agents(self.grid, agents=self._all_agents()):
            if evt.threat_type.name == "ADVERSARY_ATTACK" and evt.damage > 0:
                target = self._find_agent_by_name(evt.target_name)
                if target is not None and hasattr(target, "take_damage"):
                    target.take_damage(evt.damage)

        # hazards/weather
        self.survival.periodic_weather_damage(self.dek, self.weather)
        self.survival.periodic_weather_damage(self.thia, self.weather)


    #cell entry
    def _on_enter_cell(self, agent: Any) -> None:
        effects = self.survival.hazards_on_enter(self.grid, agent.position, weather=self.weather)
        for eff in effects:
            self.survival.apply_hazard_effect(agent, eff)

        # update risk if trap hit
        if self.grid.get_cell(agent.position).cell_type == CellType.TRAP:
            self.team.risk_map[agent.position] = self.team.risk_map.get(agent.position, 0.0) + 3.0


    #helpers


    def _count_type_in_radius(self, origin: GridPosition, cell_type: CellType, radius: int) -> int:
        count = 0
        for dx in range(-radius, radius + 1):
            for dy in range(-radius, radius + 1):
                p = self.grid.wrap_position(GridPosition(origin.x + dx, origin.y + dy))
                if self.grid.get_cell(p).cell_type == cell_type:
                    count += 1
        return count

    def _adjacent_wildlife(self) -> Optional[WildlifeCreature]:
        assert self.dek
        for p in self.grid.neighbours(self.dek.position):
            cell = self.grid.get_cell(p)
            for o in cell.occupants:
                if isinstance(o, WildlifeCreature) and o.is_alive:
                    return o
        return None

    def _all_agents(self) -> List[Any]:
        agents: List[Any] = []
        if self.dek: agents.append(self.dek)
        if self.thia: agents.append(self.thia)
        if self.father: agents.append(self.father)
        if self.brother: agents.append(self.brother)
        agents.extend(self.clan_members)
        if self.adversary: agents.append(self.adversary)
        return agents

    def _find_agent_by_name(self, name: Optional[str]) -> Optional[Any]:
        if not name:
            return None
        for a in self._all_agents():
            if getattr(a, "name", None) == name:
                return a
        return None

    def _move_occupant(self, obj: Any, old: GridPosition, new: GridPosition) -> None:
        old_cell = self.grid.get_cell(old)
        new_cell = self.grid.get_cell(new)
        if obj in old_cell.occupants:
            old_cell.occupants.remove(obj)
        new_cell.occupants.append(obj)

    def _find_nearby_empty(self, origin: GridPosition) -> Optional[GridPosition]:
        for p in self.grid.neighbours(origin):
            if self.grid.get_cell(p).is_empty():
                return p
        return None

    def _random_far_position(self, origin: GridPosition, min_dist: int) -> GridPosition:
        best = origin
        for _ in range(200):
            pos = self.grid.random_empty_position()
            if pos is None:
                break
            d = toroidal_manhattan_distance(self.grid, origin, pos)
            if d >= min_dist:
                return pos
            best = pos
        return best

