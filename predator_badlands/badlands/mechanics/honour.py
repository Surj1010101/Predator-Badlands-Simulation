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
    “clan code” of honor rules for Yautja (Predator) clan members.
    """
    NO_COWARDICE = auto()
    CLAIM_TROPHIES = auto()
    DO_NOT_ATTACK_OWN_CLAN = auto()

    class HonourSystem:
        """
        Applies honor changes and performs simple clan code evaluations.
        """

        def __init__(self) -> None:
            # Default deltas ##changing later
            self._default_deltas: dict[HonourEventType, int] = {
                HonourEventType.SUCCESSFUL_HUNT: 3,
                HonourEventType.TROPHY_DELIVERED: 5,
                HonourEventType.SURVIVAL_STEP: 1,
                HonourEventType.HELP_ALLY: 2,

                HonourEventType.FAILED_HUNT: 2,
                HonourEventType.RETREAT: 4,
                HonourEventType.CODE_VIOLATION: 6,
                HonourEventType.DEFEATED_BY_CLAN: 5,
            }

        def apply_event(self, subject: Honourable, event: HonourEvent) -> int:
            """
            Apply an honourEvent to subject.
            Returns the signed honor delta applied (positive/negative).
            """
            base = self._default_deltas.get(event.event_type, 0)
            amount = max(0, base * max(1, event.magnitude))

            if event.event_type in {
                HonourEventType.SUCCESSFUL_HUNT,
                HonourEventType.TROPHY_DELIVERED,
                HonourEventType.SURVIVAL_STEP,
                HonourEventType.HELP_ALLY,
            }:
                subject.gain_honour(amount)
                return +amount

            #negative events:
            subject.lose_honour(amount)
            return -amount

        def evaluate_code_violation(self, action: Any) -> Optional[HonourEvent]:
            """
            Check an 'action' for basic clan-code violations.
            This accepts either:
            - a dict like {"type":"RETREAT"} or {"type":"ATTACK", "target":"CLAN"}
            - or an object with attributes .type / .target_type
            """
            action_type = self._read(action, "type")
            target_type = self._read(action, "target_type")

            #Rule:NO_COWARDICE
            if action_type == "RETREAT":
                return HonourEvent(
                    event_type=HonourEventType.RETREAT,
                    magnitude=1,
                    notes="Retreated (cowardice under clan code).",
                )

            #rule:DO_NOT_ATTACK_OWN_CLAN
            if action_type == "ATTACK" and target_type in {"CLAN", "PREDATOR"}:
                return HonourEvent(
                    event_type=HonourEventType.CODE_VIOLATION,
                    magnitude=1,
                    notes="attacked own clan member (code violation).",
                )

            return None

        @staticmethod
        def _read(action: Any, key: str) -> Any:
            """
            read from dict like or attribute like action representatiaons.
            """
            if isinstance(action, dict):
                return action.get(key)
            return getattr(action, key, None)


