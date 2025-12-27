from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto
from typing import Any, Optional

from badlands.mechanics.honour import HonourSystem, HonourEvent, HonourEventType

class ClanRank(Enum):
    """
    hierarchy based on honor score.
    """
    OUTCAST = auto()
    INITIATE = auto()
    HUNTER = auto()
    WARRIOR = auto()
    ELITE = auto()


@dataclass(frozen=True)
class Trial:
    """
    A clan task/trial that tests Deck's worth.
    The engine decides success or failure and this stores intent and reward/penalty.
    """
    trial_id: str
    description: str
    honour_reward: int
    honour_penalty: int


class ClanEventType(Enum):
    TRIAL_ASSIGNED = auto()
    TRIAL_COMPLETED = auto()
    CHALLENGE_ISSUED = auto()
    CHALLENGE_RESOLVED = auto()
    ACTION_APPROVED = auto()
    ACTION_REJECTED = auto()


@dataclass(frozen=True)
class ClanEvent:
    event_type: ClanEventType
    notes: str


class ClanSystem:
    """
    clan and social mechanics:
    -clan hierarchy+trials
    -honor dynamics through honor system
    -internal conflict:father/brother challenge Dek
    """

    def __init__(self, honour_system: Optional[HonourSystem] = None) -> None:
        self.honour = honour_system or HonourSystem()

        #active trial for Dek(single trial model)
        self.active_trial: Optional[Trial] = None