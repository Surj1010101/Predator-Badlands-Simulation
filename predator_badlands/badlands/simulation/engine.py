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

# Initial world setup
    def _spawn_environment(self) -> None:
        """
        Populate traps,resources,and wildlife.
        """
        #traps and hostile terrain
        trap_count = max(5, (self.grid.width * self.grid.height) // 40)
        for _ in range(trap_count):
            pos = self.grid.random_empty_position()
            if pos is None:
                break
            self.grid.set_cell_type(pos, CellType.TRAP)

        #rare resources
        self.survival.spawn_resources(self.grid, count=8)

        #wildlife creatures
        wildlife_count = max(10, (self.grid.width * self.grid.height) // 30)
        for i in range(wildlife_count):
            pos = self.grid.random_empty_position()
            if pos is None:
                break
            kind = self.rng.choice(list(WildlifeKind))
            w = WildlifeCreature(kind=kind, position=pos, name=f"Wildlife_{i}")
            self.wildlife.append(w)
            self.grid.place_occupant(pos, w)  #don'toverwrite cell_type

    def _spawn_agents(self) -> None:
        """
        Spawn Dek exiled +minimal resources,place Thia adjacent (meet early),
        placing Father/Brother/Clan elsewhere, place adversary far away.
        """
        #Dek starts somewhere random (exiled)
        dek_pos = self.grid.random_empty_position()
        if dek_pos is None:
            raise RuntimeError("No space to place Dek.")
        self.dek = Dek(position=dek_pos)
        self.grid.place_occupant(dek_pos, self.dek)

        #resources:start inventories empty (already)

        #thia placed adjacent if possible (meet soon after)
        thia_pos = self._find_nearby_empty(dek_pos)
        if thia_pos is None:
            thia_pos = self.grid.random_empty_position()
        if thia_pos is None:
            raise RuntimeError("No space to place Thia.")
        self.thia = Thia(position=thia_pos)
        self.grid.place_occupant(thia_pos, self.thia)

        #father /Brother placed away from Dek
        father_pos = self._random_far_position(dek_pos, min_dist=8)
        self.father = Father(position=father_pos)
        self.grid.place_occupant(father_pos, self.father)

        brother_pos = self._random_far_position(dek_pos, min_dist=6)
        self.brother = Brother(position=brother_pos)
        self.grid.place_occupant(brother_pos, self.brother)

        #generic clan members
        self.clan_members = []
        for i in range(4):
            pos = self._random_far_position(dek_pos, min_dist=4)
            m = ClanMember(name=f"Clan_{i}", position=pos)
            self.clan_members.append(m)
            self.grid.place_occupant(pos, m)

        #ultimate adversary far away (goal)
        adv_pos = self._random_far_position(dek_pos, min_dist=10)
        self.adversary = UltimateAdversary(position=adv_pos, home_position=adv_pos)
        self.grid.place_occupant(adv_pos, self.adversary)
        #mark cell as adversary terrain feature:
        #self.grid.set_cell_type(adv_pos, CellType.ADVERSARY)

    def _find_nearby_empty(self, origin: GridPosition) -> Optional[GridPosition]:
        for p in self.grid.neighbours(origin):
            cell = self.grid.get_cell(p)
            if cell.is_empty():
                return p
        return None

    def _random_far_position(self, origin: GridPosition, min_dist: int) -> GridPosition:
        """
        Try multiple times to find a position at least min_dist away.
        """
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


    #agent decision policies
    def _choose_action_dek(self) -> AgentAction:
        """
        Dek chooses among:move,hunt/fight,rest,carry,pickup,repair.
        """
        assert self.dek is not None
        assert self.thia is not None
        assert self.adversary is not None

        #if standing on resource cell than pick up
        cell = self.grid.get_cell(self.dek.position)
        if cell.cell_type == CellType.RESOURCE:
            return AgentAction(ActionType.PICKUP)

        #if Thia is adjacent and Dek isn't carrying her yet,start carrying(since she can't move alone)
        if not self.dek.carrying_thia:
            if toroidal_manhattan_distance(self.grid, self.dek.position, self.thia.position) <= 1:
                return AgentAction(ActionType.START_CARRY_THIA, target=self.thia)

        #if adversary is adjacent or same cell than fight
        dist_adv = toroidal_manhattan_distance(self.grid, self.dek.position, self.adversary.position)
        if dist_adv <= 1:
            return AgentAction(ActionType.ATTACK, target=self.adversary)

        #if wildlife nearby than hunt (attack the first adjacent wildlife)
        target = self._adjacent_wildlife()
        if target is not None:
            return AgentAction(ActionType.ATTACK, target=target)

        #If stamina lower than rest
        if self.dek.stats.stamina <= 10:
            return AgentAction(ActionType.REST)

        #Move toward adversary(main quest)
        direction = self._direction_toward(self.dek.position, self.adversary.position)
        return AgentAction(ActionType.MOVE, direction=direction)

    def _choose_action_thia(self) -> AgentAction:
        """
        Thia chooses among:provide knowledge,recon,support combat indirectly.
        Movement is mostly blocked unless carried/supported.
        """
        assert self.thia is not None
        assert self.dek is not None
        assert self.adversary is not None

        #If close to adversary,provide combat support
        if toroidal_manhattan_distance(self.grid, self.thia.position, self.adversary.position) <= 3:
            return AgentAction(ActionType.NONE) #supports is handled as ahook below

        #(cheap +useful)
        return AgentAction(ActionType.NONE)

    def _choose_action_father(self) -> AgentAction:
        """
        Father patrol if Dek honor low and close,he challenges(attacks).
        """
        assert self.father is not None
        assert self.dek is not None

        if toroidal_manhattan_distance(self.grid, self.father.position, self.dek.position) <= 1 and self.dek.stats.honour < 0:
            return AgentAction(ActionType.ATTACK, target=self.dek)

        #patrol:move toward Dek if honor is very low,else random
        if self.dek.stats.honour < -5:
            d = self._direction_toward(self.father.position, self.dek.position)
            return AgentAction(ActionType.MOVE, direction=d)

        return AgentAction(ActionType.MOVE, direction=self.rng.choice(list(MoveDirection)))

    def _choose_action_brother(self) -> AgentAction:
        """
        Brother patrols and challenges Dek when honor is low.
        """
        assert self.brother is not None
        assert self.dek is not None

        if toroidal_manhattan_distance(self.grid, self.brother.position, self.dek.position) <= 1 and self.dek.stats.honour < -5:
            return AgentAction(ActionType.ATTACK, target=self.dek)

        return AgentAction(ActionType.MOVE, direction=self.rng.choice(list(MoveDirection)))

    def _choose_action_clan(self, member: ClanMember) -> AgentAction:
        """
        Generic clan members patrol randomly.
        """
        return AgentAction(ActionType.MOVE, direction=self.rng.choice(list(MoveDirection)))


#apply actions
    def _apply_action(self, agent: Any, action: AgentAction) -> None:
        """
        plays an action and applies:
        - movement + cell entry hazards
        - combat resolution
        - resource pickup
        - rest /recovery
        - carrying Thia
        """
        if action.action_type == ActionType.NONE:
            return

        if action.action_type == ActionType.MOVE:
            if isinstance(agent, (Dek, Father, Brother, ClanMember)):
                old = agent.position
                ok = agent.move(self.grid, action.direction or MoveDirection.UP)
                if ok:
                    self._move_occupant(agent, old, agent.position)
                    self._on_enter_cell(agent)

            elif isinstance(agent, Thia):
                #thia cannot move unless supported; engine doesn’t force moves here.
                return
            return

        if action.action_type == ActionType.REST:
            #recovery (Predator stamina; Synthetic energy)
            if hasattr(agent, "restore_stamina"):
                agent.restore_stamina(5)
            if hasattr(agent, "restore_energy"):
                agent.restore_energy(5)
            return

        if action.action_type == ActionType.PICKUP:
            if agent is self.dek:
                picked = self.survival.pickup_resources(self.grid, agent.position, self.dek_inventory)
                #picking up “trophy” could update honor later
            return

        if action.action_type == ActionType.START_CARRY_THIA:
            if isinstance(agent, Dek) and isinstance(action.target, Thia):
                started = agent.start_carrying_thia(action.target)
                if started:
                    action.target.set_supported_by(agent.name)
            return

        if action.action_type == ActionType.STOP_CARRY_THIA:
            if isinstance(agent, Dek) and agent.carried_thia is not None:
                agent.carried_thia.clear_support()
                agent.stop_carrying_thia()
            return

        if action.action_type == ActionType.REPAIR_THIA:
            if agent is self.dek and self.thia is not None:
                self.survival.repair_thia(self.thia, self.dek_inventory)
            return

        if action.action_type == ActionType.ATTACK:
            self._resolve_attack(attacker=agent, target=action.target)
            return

    def _resolve_attack(self, attacker: Any, target: Any) -> None:
        """
        Basic combat:
        -attacker pays stamina cost if it’s a PredatorAgent.attack()
        -applies damage to target if supported by target.take_damage()
        - awards honor for hunts and defeating the adversary
        """
        if target is None:
            return

        #indirect Thia support:if Thia is close and functional, add a small bonus
        bonus = 0
        if self.thia is not None and self.thia.is_functional:
            if toroidal_manhattan_distance(self.grid, self.thia.position,
                                           getattr(target, "position", self.thia.position)) <= 3:
                support = self.thia.support_combat_indirectly()
                if support.get("ok"):
                    bonus = int(support.get("damage_bonus", 0))

        # Predator attacking
        if hasattr(attacker, "attack"):
            attacker.attack(target, damage=10 + bonus)

        #Check if wildlife died -> successful hunt
        if isinstance(target, WildlifeCreature) and not target.is_alive:
            self.clan.record_successful_hunt(self.dek)
            #trophy mechanic: Dek “collects trophy”
            self.dek.collect_trophy(honour_gain=2, stamina_gain=3)

        #boss power is handled inside ultimateAdversary.take_damage
        if isinstance(target, UltimateAdversary) and not target.is_alive:
            #victory handled in step() end conditions
            return


#environment like wildlife + adversary and hazards
    def _environment_phase(self) -> None:
        """
        Monsters move/attack,traps may trigger (on entry handled elsewhere),
        adversary patrols +territory attacks, weather may damage.
        """
        assert self.dek is not None
        assert self.thia is not None
        assert self.adversary is not None

        #wildlife move + attack
        living_wildlife = [w for w in self.wildlife if w.is_alive]
        for w in living_wildlife:
            old = w.position
            new_pos = w.decide_move(self.grid)
            if new_pos != old:
                w.position = new_pos
                self._move_occupant(w, old, new_pos)
                # wildlife can also trigger traps.

            #Attack nearest agent if close
            evt = w.maybe_attack(self.grid, agents=self._all_agents())
            if evt and evt.damage > 0:
                target = self._find_agent_by_name(evt.target_name)
                if target is not None and hasattr(target, "take_damage"):
                    target.take_damage(evt.damage)

        #adversary patrol(adaptation is inside decide_patrol_move)
        old_adv = self.adversary.position
        new_adv = self.adversary.decide_patrol_move(self.grid)
        if new_adv != old_adv:
            self.adversary.position = new_adv
            self._move_occupant(self.adversary, old_adv, new_adv)

        #territory warnings and attacks
        events = self.adversary.observe_agents(self.grid, agents=self._all_agents())
        for evt in events:
            if evt.threat_type.name == "ADVERSARY_ATTACK" and evt.damage > 0:
                target = self._find_agent_by_name(evt.target_name)
                if target is not None and hasattr(target, "take_damage"):
                    target.take_damage(evt.damage)

        #weather periodic damage
        self.survival.periodic_weather_damage(self.dek, self.weather)
        self.survival.periodic_weather_damage(self.thia, self.weather)


#cell entry:hazards + pickup hooks
    def _on_enter_cell(self, agent: Any) -> None:
        """
        Called after a successful movement for hazards + resource pickup.
        """
        effects = self.survival.hazards_on_enter(self.grid, agent.position, weather=self.weather)
        for eff in effects:
            self.survival.apply_hazard_effect(agent, eff)

        #auto-pickup resources when Dek enters a resource cell
        if agent is self.dek:
            cell = self.grid.get_cell(agent.position)
            if cell.cell_type == CellType.RESOURCE:
                self.survival.pickup_resources(self.grid, agent.position, self.dek_inventory)

    #grid occupant bookkeeping

    def _move_occupant(self, obj: Any, old: GridPosition, new: GridPosition) -> None:
        old_cell = self.grid.get_cell(old)
        new_cell = self.grid.get_cell(new)

        if obj in old_cell.occupants:
            old_cell.occupants.remove(obj)
        new_cell.occupants.append(obj)


    #utility helpers


    def _all_agents(self) -> List[Any]:
        agents: List[Any] = []
        if self.dek: agents.append(self.dek)
        if self.thia: agents.append(self.thia)
        if self.father: agents.append(self.father)
        if self.brother: agents.append(self.brother)
        agents.extend(self.clan_members)
        agents.append(self.adversary)
        return agents

    def _find_agent_by_name(self, name: Optional[str]) -> Optional[Any]:
        if not name:
            return None
        for a in self._all_agents():
            if getattr(a, "name", None) == name:
                return a
        return None

    def _adjacent_wildlife(self) -> Optional[WildlifeCreature]:
        assert self.dek is not None
        for p in self.grid.neighbours(self.dek.position):
            cell = self.grid.get_cell(p)
            for o in cell.occupants:
                if isinstance(o, WildlifeCreature) and o.is_alive:
                    return o
        return None

    def _direction_toward(self, start: GridPosition, goal: GridPosition) -> MoveDirection:
        """
        Pick a move direction that reduces toroidal Manhattan distance.
        """
        best_dir = MoveDirection.UP
        best_dist = 10**9

        for d in MoveDirection:
            dx, dy = 0, 0
            if d == MoveDirection.UP: dy = -1
            if d == MoveDirection.DOWN: dy = 1
            if d == MoveDirection.LEFT: dx = -1
            if d == MoveDirection.RIGHT: dx = 1

            nxt = self.grid.wrap_position(GridPosition(start.x + dx, start.y + dy))
            dist = toroidal_manhattan_distance(self.grid, nxt, goal)
            if dist < best_dist:
                best_dist = dist
                best_dir = d

        return best_dir