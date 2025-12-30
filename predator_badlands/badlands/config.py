from __future__ import annotations

from dataclasses import dataclass
from typing import Tuple


@dataclass
class SimulationConfig:
    """Configuration for the Predator Badlands simulation."""

    #grid settings
    grid_size: Tuple[int, int] = (20, 20)

    #simulation settings
    max_steps: int = 300
    random_seed: int = 42

    #RLsettings (Task h)
    enable_online_learning: bool = False
    learning_rate: float = 0.2
    discount_factor: float = 0.95
    exploration_epsilon: float = 0.15
    epsilon_decay: float = 0.999
    epsilon_min: float = 0.05

    # Procedural generation settings
    enable_dynamic_world: bool = False
    enable_adversary_adaptation: bool = False
    trap_spawn_prob: float = 0.03
    trap_decay_prob: float = 0.01
    weather_change_prob: float = 0.05
    adversary_pattern_shift_period: int = 25

