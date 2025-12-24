from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto
from typing import Any, Optional, Protocol


class HonourEventType(Enum):
    """
    actions that affect honor/reputation.
    """
    SUCCESSFUL_HUNT = auto()
    TROPHY_DELIVERED = auto()
    SURVIVAL_STEP = auto()
    HELP_ALLY = auto()

    FAILED_HUNT = auto()
    RETREAT = auto()
    CODE_VIOLATION = auto()
    DEFEATED_BY_CLAN = auto()


@dataclass(frozen=True)
class HonourEvent:
    """
    An honor change event (positive or negative).
    """
    event_type: HonourEventType
    magnitude: int = 1
    notes: str = ""


class Honourable(Protocol):
    """
    anything that can gain/lose honor.
    (gain_honor/lose_honor exist).
    """
    def gain_honour(self, amount: int) -> None: ...
    def lose_honour(self, amount: int) -> None: ...


class YautjaCodeRule(Enum):
    """
    “clan code” of honour rules for Yautja (Predator) clan members.
    """
    NO_COWARDICE = auto()
    CLAIM_TROPHIES = auto()
    DO_NOT_ATTACK_OWN_CLAN = auto()


