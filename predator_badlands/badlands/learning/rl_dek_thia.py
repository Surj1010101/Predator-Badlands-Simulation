from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto
from typing import Any, Dict, Hashable, List, Optional, Tuple

from badlands.learning.qlearning import QLearningAgent, QLearningConfig
from badlands.grid import ToroidalGrid, GridPosition, CellType
from badlands.agents.predators import MoveDirection


class ThiaSignal(Enum):
    NONE = auto()
    RECON = auto()
    SUPPORT = auto()
    KNOWLEDGE = auto()
    REST = auto()


@dataclass
class TeamMemory:
    """
    Shared memory enabling coordination + emergent behavior.
    risk_map[(x,y)] -> risk score (higher =more dangerous)
    thia_signal -> last high level signal chosen by Thia
    """
    risk_map: Dict[GridPosition, float]
    thia_signal: ThiaSignal = ThiaSignal.NONE

    def __init__(self) -> None:
        self.risk_map = {}
        self.thia_signal = ThiaSignal.NONE


def bin_value(x: int, thresholds: List[int]) -> int:
    """
    Convert x to a small bin index based on thresholds.
    thresholds [5,10] gives bins: <=5 ->0, <=10 ->1, else ->2
    """
    for i, t in enumerate(thresholds):
        if x <= t:
            return i
    return len(thresholds)


def toroidal_manhattan_distance(grid: ToroidalGrid, a: GridPosition, b: GridPosition) -> int:
    dx = abs(a.x - b.x)
    dy = abs(a.y - b.y)
    dx = min(dx, grid.width - dx)
    dy = min(dy, grid.height - dy)
    return dx + dy


class DekActionId(Enum):
    MOVE_UP = 0
    MOVE_DOWN = 1
    MOVE_LEFT = 2
    MOVE_RIGHT = 3
    REST = 4
    ATTACK = 5
    PICKUP = 6
    START_CARRY_THIA = 7
    REPAIR_THIA = 8
    NONE = 9


class ThiaActionId(Enum):
    NONE = 0
    RECON = 1
    SUPPORT = 2
    KNOWLEDGE = 3
    REST = 4


class DekRLController:
    """
    Q-learning controller for Dek.
    """
    def __init__(self, cfg: QLearningConfig, seed: int | None = None) -> None:
        self.agent = QLearningAgent(cfg, seed=seed)

    def available_actions(self, context: Dict[str, Any]) -> List[int]:
        actions = [
            DekActionId.MOVE_UP.value,
            DekActionId.MOVE_DOWN.value,
            DekActionId.MOVE_LEFT.value,
            DekActionId.MOVE_RIGHT.value,
            DekActionId.REST.value,
        ]
        if context.get("can_attack", False):
            actions.append(DekActionId.ATTACK.value)
        if context.get("on_resource", False):
            actions.append(DekActionId.PICKUP.value)
        if context.get("can_start_carry", False):
            actions.append(DekActionId.START_CARRY_THIA.value)
        if context.get("can_repair_thia", False):
            actions.append(DekActionId.REPAIR_THIA.value)
        return actions

    def discretise_state(self, grid: ToroidalGrid, team: TeamMemory, context: Dict[str, Any]) -> Hashable:
        """
        Small discrete state for tabular learning.
        """
        dist_bin = bin_value(int(context["dist_to_adversary"]), [1, 3, 6, 10])
        stamina_bin = bin_value(int(context["stamina"]), [10, 30, 60])
        health_bin = bin_value(int(context["health"]), [20, 50, 80])
        traps_near_bin = bin_value(int(context["traps_near"]), [0, 1, 3, 6])
        carrying = 1 if context["carrying_thia"] else 0
        thia_sig = int(team.thia_signal.value)

        #risk ahead (average risk of neighboring cells)
        risk = 0.0
        for p in grid.neighbours(context["position"]):
            risk += team.risk_map.get(p, 0.0)
        risk_bin = bin_value(int(risk), [0, 1, 3, 6])

        return (dist_bin, stamina_bin, health_bin, traps_near_bin, carrying, thia_sig, risk_bin)

    def choose(self, state: Hashable, actions: List[int]) -> int:
        return self.agent.select_action(state, actions)

    def learn(self, s: Hashable, a: int, r: float, s2: Hashable, a2: List[int]) -> None:
        self.agent.update(s, a, r, s2, a2)
        self.agent.decay_epsilon()


class ThiaRLController:
    """
    Q-learning controller for Thia.
    """
    def __init__(self, cfg: QLearningConfig, seed: int | None = None) -> None:
        self.agent = QLearningAgent(cfg, seed=seed)

    def available_actions(self, context: Dict[str, Any]) -> List[int]:
        actions = [ThiaActionId.NONE.value, ThiaActionId.REST.value]
        if context.get("can_recon", False):
            actions.append(ThiaActionId.RECON.value)
        actions.append(ThiaActionId.KNOWLEDGE.value)
        actions.append(ThiaActionId.SUPPORT.value)
        return actions

    def discretise_state(self, grid: ToroidalGrid, context: Dict[str, Any]) -> Hashable:
        dist_bin = bin_value(int(context["dist_to_adversary"]), [1, 3, 6, 10])
        energy_bin = bin_value(int(context["energy"]), [10, 30, 60])
        supported = 1 if context["supported"] else 0
        traps_near_bin = bin_value(int(context["traps_near"]), [0, 1, 3, 6])
        return (dist_bin, energy_bin, supported, traps_near_bin)

    def choose(self, state: Hashable, actions: List[int]) -> int:
        return self.agent.select_action(state, actions)

    def learn(self, s: Hashable, a: int, r: float, s2: Hashable, a2: List[int]) -> None:
        self.agent.update(s, a, r, s2, a2)
        self.agent.decay_epsilon()

