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



class WildlifeCreature(BaseAgent):
    """
    Smaller creatures/wildlife that threaten agents or degrade resources.
    """

    def __init__(self, kind: WildlifeKind, position: GridPosition, name: Optional[str] = None) -> None:
        super().__init__(name=name or f"Wildlife({kind.name})", position=position)
        self.kind = kind
        self.stats = WildlifeStats()

    def to_state(self) -> AgentState:
        return AgentState(
            name=self.name,
            health=self.stats.health,
            stamina=0,
            honour=0,
            position=self.position,
        )

    @property
    def is_alive(self) -> bool:
        return self.stats.health > 0

    def take_damage(self, amount: int) -> None:
        self.stats.health = max(0, self.stats.health - max(0, amount))

    def decide_move(self, grid: ToroidalGrid) -> GridPosition:
        """
        Simple roaming:choose a random adjacent neighbor.
        """
        neighbours = list(grid.neighbours(self.position))
        if not neighbours:
            return self.position
        return neighbours[0]

    def maybe_attack(self, grid: ToroidalGrid, agents: Iterable[Any]) -> Optional[ThreatEvent]:
        """
        If an agent is within aggression radius, generate an attack event.
        The engine can apply damage callingit  take_damage on target).
        """
        if not self.is_alive:
            return None

        closest: Tuple[int, Optional[Any]] = (10**9, None)
        for a in agents:
            if not hasattr(a, "position"):
                continue
            dist = toroidal_manhattan_distance(grid, self.position, a.position)  # type: ignore[attr-defined]
            if dist < closest[0]:
                closest = (dist, a)

        dist, target = closest
        if target is None or dist > self.stats.aggression_radius:
            return None

        target_name = getattr(target, "name", "Unknown")
        return ThreatEvent(
            threat_type=ThreatType.WILDLIFE_ATTACK,
            source_name=self.name,
            target_name=target_name,
            position=self.position,
            damage=self.stats.attack_damage,
            notes=f"{self.name} attacks {target_name}.",
        )

    def maybe_degrade_resources(self, grid: ToroidalGrid) -> Optional[ThreatEvent]:
        """
        If standing on a resource cell degrade it (event only).
        The engine will decides what 'resource degrade' means.
        """
        if not self.is_alive:
            return None

        cell = grid.get_cell(self.position)
        if cell.cell_type != CellType.RESOURCE:
            return None

        return ThreatEvent(
            threat_type=ThreatType.RESOURCE_DEGRADED,
            source_name=self.name,
            target_name=None,
            position=self.position,
            damage=0,
            notes=f"{self.name} damages/consumes local resources (amount={self.stats.resource_damage}).",
        )


#ultimate adversary agent like the boss

@dataclass
class AdversaryStats:
    """
    Boss level threat.
    """
    max_health: int = 500
    health: int = 500

    attack_damage: int = 25
    territory_radius: int = 5

    flat_damage_reduction: int = 2
    percent_damage_reduction: float = 0.15  # 15% reduction


    can_move: bool = True


@dataclass
class AdversaryMemory:
    """
    Lightweight online adaptation memory.
    We track where intrusions happen which is heatmap. Patrol will bias toward hotspots.
    """
    intrusion_heat: Dict[GridPosition, int] = field(default_factory=dict)

    def record_intrusion(self, pos: GridPosition) -> None:
        self.intrusion_heat[pos] = self.intrusion_heat.get(pos, 0) + 1

    def hottest_positions(self) -> List[GridPosition]:
        if not self.intrusion_heat:
            return []
        return sorted(self.intrusion_heat.keys(), key=lambda p: self.intrusion_heat[p], reverse=True)


class UltimateAdversary(BaseAgent):
    """
    Boss-level creature central to Dek’s quest.
    """

    def __init__(self, position: GridPosition, home_position: Optional[GridPosition] = None) -> None:
        super().__init__(name="Ultimate Adversary", position=position)
        self.stats = AdversaryStats()
        self.home_position = home_position or position
        self.memory = AdversaryMemory()

    def to_state(self) -> AgentState:
        return AgentState(
            name=self.name,
            health=self.stats.health,
            stamina=0,
            honour=0,
            position=self.position,
        )

    @property
    def is_alive(self) -> bool:
        return self.stats.health > 0

    #damage handling
    def take_damage(self, amount: int) -> int:
        """
        Apply damage to the adversary with resilience.
        Returns the final applied damage (after reductions) for loggin.
        """
        if not self.is_alive:
            return 0

        raw = max(0, amount)
        reduced = max(0, raw - self.stats.flat_damage_reduction)
        reduced = int(reduced * (1.0 - self.stats.percent_damage_reduction))

        self.stats.health = max(0, self.stats.health - reduced)
        return reduced


    #territory check

    def in_territory(self, grid: ToroidalGrid, pos: GridPosition) -> bool:
        """
        True if the position is within the adversarys territory radius.
        """
        dist = toroidal_manhattan_distance(grid, self.home_position, pos)
        return dist <= self.stats.territory_radius

    def observe_agents(self, grid: ToroidalGrid, agents: Iterable[Any]) -> List[ThreatEvent]:
        """
        Generate territory warnings /attacks based on agent positions.
        This is where the adversary "presents risk to any agent entering its territory".
        the engine can apply damage.
        """
        events: List[ThreatEvent] = []
        if not self.is_alive:
            return events

        for a in agents:
            if not hasattr(a, "position"):
                continue
            agent_pos = a.position
            if self.in_territory(grid, agent_pos):
                agent_name = getattr(a, "name", "Unknown")
                # Record for adaptation
                self.memory.record_intrusion(agent_pos)

                #warning event
                events.append(
                    ThreatEvent(
                        threat_type=ThreatType.TERRITORY_WARNING,
                        source_name=self.name,
                        target_name=agent_name,
                        position=agent_pos,
                        notes=f"{agent_name} entered {self.name}'s territory.",
                    )
                )

        #immediate attack if an agent is very close to the boss
        closest = self._closest_agent_in_territory(grid, agents)
        if closest is not None:
            dist, target = closest
            if dist <= 1:  # "contact range"attack
                tname = getattr(target, "name", "Unknown")
                events.append(
                    ThreatEvent(
                        threat_type=ThreatType.ADVERSARY_ATTACK,
                        source_name=self.name,
                        target_name=tname,
                        position=self.position,
                        damage=self.stats.attack_damage,
                        notes=f"{self.name} strikes {tname} at close range.",
                    )
                )

        return events

    def _closest_agent_in_territory(self, grid: ToroidalGrid, agents: Iterable[Any]) -> Optional[Tuple[int, Any]]:
        """
        Find the closest agent within territory.
        Returns (distance,agent) or None if no agents in territory.
        """
        best_dist = 10 ** 9
        best_agent: Optional[Any] = None

        for a in agents:
            if not hasattr(a, "position"):
                continue
            ap = a.position
            if not self.in_territory(grid, ap):
                continue
            dist = toroidal_manhattan_distance(grid, self.position, ap)
            if dist < best_dist:
                best_dist = dist
                best_agent = a

        if best_agent is None:
            return None
        return best_dist, best_agent

    #patrol movement and adaptation
    def decide_patrol_move(self, grid: ToroidalGrid) -> GridPosition:
        """
        Patrol behavior with (simple online adaptation):

        -movement toward the hottest intrusion area.
        -otherwise, patrol within territory around home_position.
        -always returns an adjacent move (or stay) so it obeys the grid model.
        """
        if not self.is_alive or not self.stats.can_move:
            return self.position

        neighbours = list(grid.neighbours(self.position))
        allowed = [p for p in neighbours if self.in_territory(grid, p)]
        if not allowed:
            return self.position

        hot = self.memory.hottest_positions()
        if not hot:
            return allowed[0]

        # Move toward the hottest position by choosing the neighbor that reduces distance the most
        target = hot[0]
        best = allowed[0]
        best_dist = toroidal_manhattan_distance(grid, best, target)

        for p in allowed[1:]:
            d = toroidal_manhattan_distance(grid, p, target)
            if d < best_dist:
                best = p
                best_dist = d

        return best






