from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, Optional

from badlands.agents.predators import MoveDirection
from badlands.grid import GridPosition, ToroidalGrid
from badlands.agents.adversary import UltimateAdversary


@dataclass
class StrategyCounters:
    approach_dir: Dict[MoveDirection, int] = field(default_factory=dict)
    rest_count: int = 0
    carry_count: int = 0
    total_steps: int = 0

    def record(self, move_dir: Optional[MoveDirection], rested: bool, carrying: bool) -> None:
        self.total_steps += 1
        if move_dir is not None:
            self.approach_dir[move_dir] = self.approach_dir.get(move_dir, 0) + 1
        if rested:
            self.rest_count += 1
        if carrying:
            self.carry_count += 1


class AdversaryCounterLearner:
    """
    Very lightweight online adaptation:
    -If Dek repeatedly approaches from one direction than adversary increases patrol bias and territory control.
    -if Dek rests often than adversary expands territory radius (more pressure).
    - If Dek carries Thia often -> adversary becomes more aggressive (bigger attack).
    """

    def __init__(self) -> None:
        self.counters = StrategyCounters()

    def observe_dek(self, move_dir: Optional[MoveDirection], rested: bool, carrying_thia: bool) -> None:
        self.counters.record(move_dir, rested, carrying_thia)

    def apply(self, grid: ToroidalGrid, adversary: UltimateAdversary) -> None:
        if not adversary.is_alive:
            return

        steps = max(1, self.counters.total_steps)

        rest_rate = self.counters.rest_count / steps
        carry_rate = self.counters.carry_count / steps

        #expand territory if Dek rests a lot (pressures passive strategies)
        if rest_rate > 0.20:
            adversary.stats.territory_radius = min(8, adversary.stats.territory_radius + 1)

        #increase attack damage slightly if Dek is often slowed by carrying
        if carry_rate > 0.30:
            adversary.stats.attack_damage = min(35, adversary.stats.attack_damage + 1)

        #bias patrol memory by adding "virtual intrusions"
        if self.counters.approach_dir:
            common_dir = max(self.counters.approach_dir, key=self.counters.approach_dir.get)
            #creates a position one step from adversary in that direction and mark it as hot
            dx, dy = 0, 0
            if common_dir == MoveDirection.UP: dy = -1
            if common_dir == MoveDirection.DOWN: dy = 1
            if common_dir == MoveDirection.LEFT: dx = -1
            if common_dir == MoveDirection.RIGHT: dx = 1

            hot = grid.wrap_position(GridPosition(adversary.position.x + dx, adversary.position.y + dy))
            adversary.memory.record_intrusion(hot)

