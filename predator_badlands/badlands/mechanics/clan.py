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


    #heirarchy
    def rank_for_honour(self, honour_score: int) -> ClanRank:
        """
        convert honor score to a clan rank.
        """
        if honour_score < -10:
            return ClanRank.OUTCAST
        if honour_score < 10:
            return ClanRank.INITIATE
        if honour_score < 25:
            return ClanRank.HUNTER
        if honour_score < 50:
            return ClanRank.WARRIOR
        return ClanRank.ELITE


    #trials
    def assign_trial_if_none(self, dek: Any) -> Optional[ClanEvent]:
        """
        If Dek has no trial,assign one based on his current honor/rank.
        """
        if self.active_trial is not None:
            return None

        honour_score = getattr(getattr(dek, "stats", None), "honour", 0)
        rank = self.rank_for_honour(honour_score)

        #trial ladder
        if rank in {ClanRank.OUTCAST, ClanRank.INITIATE}:
            self.active_trial = Trial(
                trial_id="TRIAL_1_HUNT",
                description="Prove worth: hunt a creature and survive.",
                honour_reward=6,
                honour_penalty=4,
            )
        elif rank == ClanRank.HUNTER:
            self.active_trial = Trial(
                trial_id="TRIAL_2_TROPHY",
                description="Bring trophies to the clan to raise your status.",
                honour_reward=8,
                honour_penalty=5,
            )
        elif rank == ClanRank.WARRIOR:
            self.active_trial = Trial(
                trial_id="TRIAL_3_TERRITORY",
                description="Enter the adversary’s territory and return alive.",
                honour_reward=10,
                honour_penalty=6,
            )
        else:
            self.active_trial = Trial(
                trial_id="TRIAL_4_ASCENSION",
                description="Defeat a rival challenger and earn elite honour.",
                honour_reward=12,
                honour_penalty=8,
            )

        return ClanEvent(ClanEventType.TRIAL_ASSIGNED, f"Trial assigned: {self.active_trial.description}")

    def complete_trial(self, dek: Any, success: bool) -> ClanEvent:
        """
        change the current trial (success or failure) and apply honor changes.
        """
        if self.active_trial is None:
            return ClanEvent(ClanEventType.TRIAL_COMPLETED, "No active trial to complete.")

        trial = self.active_trial
        self.active_trial = None

        if success:
            #TROPHY_DELIVERED or SUCCESSFUL_HUNT depending on trial id
            event_type = HonourEventType.TROPHY_DELIVERED if "TROPHY" in trial.trial_id else HonourEventType.SUCCESSFUL_HUNT
            self.honour.apply_event(dek, HonourEvent(event_type=event_type, magnitude=1, notes=trial.description))
            #extra reward from trial
            dek.gain_honour(trial.honour_reward)
            return ClanEvent(ClanEventType.TRIAL_COMPLETED, f"Trial success: +{trial.honour_reward} honour.")
        else:
            dek.lose_honour(trial.honour_penalty)
            self.honour.apply_event(dek, HonourEvent(event_type=HonourEventType.FAILED_HUNT, magnitude=1,
                                                     notes=trial.description))
            return ClanEvent(ClanEventType.TRIAL_COMPLETED, f"Trial failure: -{trial.honour_penalty} honour.")



        #honor dynamics (events)

    def record_successful_hunt(self, dek: Any) -> None:
        self.honour.apply_event(dek, HonourEvent(HonourEventType.SUCCESSFUL_HUNT, notes="Successful hunt."))

    def record_trophy_delivered(self, dek: Any) -> None:
        self.honour.apply_event(dek, HonourEvent(HonourEventType.TROPHY_DELIVERED, notes="Delivered trophy."))

    def record_survival_step(self, dek: Any) -> None:
        self.honour.apply_event(dek, HonourEvent(HonourEventType.SURVIVAL_STEP, notes="Survived harsh conditions."))

    def record_retreat_or_violation(self, dek: Any, action: Any) -> Optional[ClanEvent]:
        """
        analyze a Dek action against clan code. If violation,apply penalty and return a clan event.
        """
        violation = self.honour.evaluate_code_violation(action)
        if violation is None:
            return None

        self.honour.apply_event(dek, violation)
        return ClanEvent(ClanEventType.ACTION_REJECTED, f"Clan rejects action: {violation.notes}")

    #internal conflict events (father/brother)
    def maybe_issue_challenge(self, dek: Any, father: Any = None, brother: Any = None) -> Optional[ClanEvent]:
        """
        Decide if Father/Brother challenge Dek based on honor and recent behavior.
        Engine can call this occasionally
        """
        honour_score = getattr(getattr(dek, "stats", None), "honour", 0)

        # Father challenges if Deck's honor too low
        if father is not None and honour_score < 0:
            return ClanEvent(ClanEventType.CHALLENGE_ISSUED, "Father challenges Dek: prove your worth.")

        # Brother challenges if Dek is weak/disgraced
        if brother is not None and honour_score < -5:
            return ClanEvent(ClanEventType.CHALLENGE_ISSUED, "Brother challenges Dek: rivalry.")

        return None

    def resolve_challenge(self, dek: Any, won: bool) -> ClanEvent:
        """
        Resolve a clan challenge (combat/trial outcome).
        """
        if won:
            dek.gain_honour(6)
            return ClanEvent(ClanEventType.CHALLENGE_RESOLVED, "Dek wins the challenge: honour rises.")
        else:
            self.honour.apply_event(dek, HonourEvent(HonourEventType.DEFEATED_BY_CLAN, notes="Lost clan challenge."))
            return ClanEvent(ClanEventType.CHALLENGE_RESOLVED, "Dek loses the challenge: honour falls.")