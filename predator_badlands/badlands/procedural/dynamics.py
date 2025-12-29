from __future__ import annotations

from dataclasses import dataclass
from typing import Optional
import random

from badlands.grid import ToroidalGrid, CellType, GridPosition
from badlands.mechanics.survival import WeatherState, WeatherType
from badlands.agents.adversary import UltimateAdversary


@dataclass
class DynamicWorldConfig:
    trap_spawn_prob: float = 0.03
    trap_decay_prob: float = 0.01
    weather_change_prob: float = 0.05
    adversary_pattern_shift_period: int = 25  # every N steps, shift behaviour slightly


class DynamicWorld:
    """
     generation at runtime:
    - hazards spawn/decay over time
    - weather changes
    - adversary pattern shifts during runtime
    """

    def __init__(self, cfg: DynamicWorldConfig, seed: Optional[int] = None) -> None:
        self.cfg = cfg
        self.rng = random.Random(seed)

    def step_update(self, grid: ToroidalGrid, step: int, weather: WeatherState, adversary: UltimateAdversary) -> None:
        self._update_traps(grid)
        self._update_weather(weather)
        self._update_adversary_pattern(grid, step, adversary)

    def _update_traps(self, grid: ToroidalGrid) -> None:
        # spawn
        if self.rng.random() < self.cfg.trap_spawn_prob:
            pos = grid.random_empty_position()
            if pos is not None:
                grid.set_cell_type(pos, CellType.TRAP)

        #decay(remove a random trap)
        if self.rng.random() < self.cfg.trap_decay_prob:
            for _ in range(50):
                pos = GridPosition(self.rng.randrange(grid.width), self.rng.randrange(grid.height))
                if grid.get_cell(pos).cell_type == CellType.TRAP:
                    grid.clear_cell(pos)
                    break

    def _update_weather(self, weather: WeatherState) -> None:
        if self.rng.random() >= self.cfg.weather_change_prob:
            return

        choice = self.rng.choice([WeatherType.CLEAR, WeatherType.SANDSTORM, WeatherType.ACID_RAIN, WeatherType.EXTREME_COLD])
        weather.weather_type = choice

        if choice == WeatherType.CLEAR:
            weather.extra_move_cost = 0
            weather.periodic_damage = 0
            weather.notes = "Clear conditions."
        elif choice == WeatherType.SANDSTORM:
            weather.extra_move_cost = 1
            weather.periodic_damage = 0
            weather.notes = "Sandstorm: movement harder."
        elif choice == WeatherType.ACID_RAIN:
            weather.extra_move_cost = 0
            weather.periodic_damage = 1
            weather.notes = "Acid rain: minor ongoing damage."
        else:  # EXTREME_COLD
            weather.extra_move_cost = 1
            weather.periodic_damage = 1
            weather.notes = "Extreme cold: drains stamina and health."

    def _update_adversary_pattern(self, grid: ToroidalGrid, step: int, adversary: UltimateAdversary) -> None:
        if step % self.cfg.adversary_pattern_shift_period != 0:
            return

        #changing shift "home or territory" to evolve patterns at runtime
        #makes the boss feel less static and forces new strategies
        nbs = list(grid.neighbours(adversary.home_position))
        if nbs:
            adversary.home_position = nbs[self.rng.randrange(len(nbs))]

        #make territory smaller or larger(dynamic difficulty)
        delta = self.rng.choice([-1, 0, 1])
        adversary.stats.territory_radius = max(3, min(8, adversary.stats.territory_radius + delta))

