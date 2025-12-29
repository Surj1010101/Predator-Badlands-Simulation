from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Hashable, List, Tuple
import random


@dataclass
class QLearningConfig:
    alpha: float = 0.2 #learning rate
    gamma: float = 0.95 #discount factor
    epsilon: float = 0.15#exploration probability
    epsilon_decay: float = 0.999
    epsilon_min: float = 0.05


class QTable:
    """
    Simple tabular Q-learning using a dict:
      Q[(state, action)] -> value
    """
    def __init__(self) -> None:
        self.q: Dict[Tuple[Hashable, int], float] = {}

    def get(self, state: Hashable, action: int) -> float:
        return self.q.get((state, action), 0.0)

    def set(self, state: Hashable, action: int, value: float) -> None:
        self.q[(state, action)] = value

    def best_action(self, state: Hashable, actions: List[int]) -> int:
        best = actions[0]
        best_val = self.get(state, best)
        for a in actions[1:]:
            v = self.get(state, a)
            if v > best_val:
                best_val = v
                best = a
        return best


class QLearningAgent:
    """
    Epsilon-greedy Q-learning agent.
    """
    def __init__(self, config: QLearningConfig, seed: int | None = None) -> None:
        self.cfg = config
        self.table = QTable()
        self.rng = random.Random(seed)

    def select_action(self, state: Hashable, actions: List[int]) -> int:
        if not actions:
            raise ValueError("No available actions to select from.")
        if self.rng.random() < self.cfg.epsilon:
            return self.rng.choice(actions)
        return self.table.best_action(state, actions)

    def update(self, state: Hashable, action: int, reward: float, next_state: Hashable, next_actions: List[int]) -> None:
        old_q = self.table.get(state, action)
        next_best = 0.0
        if next_actions:
            best_next_action = self.table.best_action(next_state, next_actions)
            next_best = self.table.get(next_state, best_next_action)

        new_q = old_q + self.cfg.alpha * (reward + self.cfg.gamma * next_best - old_q)
        self.table.set(state, action, new_q)

    def decay_epsilon(self) -> None:
        self.cfg.epsilon = max(self.cfg.epsilon_min, self.cfg.epsilon * self.cfg.epsilon_decay)

