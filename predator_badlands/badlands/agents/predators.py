from __future__ import annotations
from dataclasses import dataclass
from enum import Enum,auto
from typing import Optional, Any, TYPE_CHECKING

from badlands.agents.base import BaseAgent, AgentState
from badlands.grid import GridPosition, ToroidalGrid

if TYPE_CHECKING:
    from badlands.agents.synthetics import Thia
    #this is to avoid runtime issues if thia is not implemnt yet.



class MoveDirection(Enum):
    """Movement directions to adjacent cells on the grid."""
    UP = auto()
    DOWN = auto()
    LEFT = auto()
    RIGHT = auto()
    STAY = auto()

@dataclass
class PredatorStats:
    """Core attributes for predator agents."""
    max_health: int = 100
    max_stamina: int = 100
    health: int = 100
    stamina: int = 100
    honour: int = 0

class PredatorAgent(BaseAgent):
    """Base class for predator clan members in the Badlands simulation.
    has health, stamina, honour attributes and can move on the grid."""

    BASE_MOVE_COST: int = 1
    CARRY_THIA_EXTRA_MOVE_COST: int = 1
    ATTACK_COST: int = 5
    START_CARRY_COST: int = 2
    #stamina costs changing it laater

    def __init__(self, name: str, position: GridPosition) -> None:
        super().__init__(name=name, position=position)
        self.stats = PredatorStats()

        self.carrying_thia: bool = False
        self.carried_thia: Optional["Thia"] = None
        #this is carrying Thia or another clan member



    #state helper
    def to_state(self) -> AgentState:
        """Returns a snapshot of this predator's current state."""
        return AgentState(
            name=self.name,
            health=self.stats.health,
            stamina=self.stats.stamina,
            honour=self.stats.honour,
            position=self.position,
        )

    @property
    def is_alive(self) -> bool:
        return self.stats.health > 0


    #honour
    def gain_honour(self, amount: int) -> None:
        """Increase honour."""
        self.stats.honour += max(0, amount)

    def lose_honour(self, amount: int) -> None:
        """Decrease honour."""
        self.stats.honour -= max(0, amount)

    def _spend_stamina(self, amount: int) -> bool:
        """
        Attempt to spend stamina.Returns True on pass,False if not enough.
        """
        if amount <= 0:
            return True
        if self.stats.stamina < amount:
            return False
        self.stats.stamina -= amount
        return True

    def take_damage(self, amount: int) -> None:
        """
        Apply damage to the Predator. Health cannot go below 0.
        """
        self.stats.health = max(0, self.stats.health - max(0, amount))

    def heal(self, amount: int) -> None:
        """
        Heal some health (by, trophies, rest, or equipment).
        """
        new_health = self.stats.health + max(0, amount)
        self.stats.health = min(self.stats.max_health, new_health)

    def restore_stamina(self, amount: int) -> None:
        """
        Stamina goes back up when the agent rests or uses a resource.
        """
        new_stamina = self.stats.stamina + max(0, amount)
        self.stats.stamina = min(self.stats.max_stamina, new_stamina)

        # movement
        def movement_cost(self) -> int:
            """
            Return the stamina cost for one move.
            Moving uses stamina. If Dek is carrying Thia,the move costs extra stamina.
            """
            cost = self.BASE_MOVE_COST
            if self.carrying_thia:
                cost += self.CARRY_THIA_EXTRA_MOVE_COST
            return cost

        def move(self, grid: ToroidalGrid, direction: MoveDirection) -> bool:
            """
            Move this Predator one cell in the given direction.
            - The Predator can only move to a neighbor (adjacent) cell.
            - The grid wraps around at the edges (toroidal).
            - Moving uses stamina (see movement_cost()).
            - If the Predator has no stamina for the move, or is dead, it does not move.

            Returns:
            True if the move happened, otherwise False.
            """
            if not self.is_alive:
                return False

            cost = self.movement_cost()
            if not self._spend_stamina(cost):
                return False

            dx, dy = 0, 0
            if direction == MoveDirection.UP:
                dy = -1
            elif direction == MoveDirection.DOWN:
                dy = 1
            elif direction == MoveDirection.LEFT:
                dx = -1
            elif direction == MoveDirection.RIGHT:
                dx = 1

            target = grid.wrap_position(
                GridPosition(self.position.x + dx, self.position.y + dy)
            )

            # update position
            self.position = target

            # If carrying Thia keep Thia in the same cell
            if self.carrying_thia and self.carried_thia is not None:
                self.carried_thia.position = target

            return True



    #combat
    def attack(self, target: "PredatorAgent | Any", damage: int = 10) -> bool:
        """
        Attack a target.

        - Uses stamina (ATTACK_COST).
        - If there is enough stamina, deal `damage` to the target (if it supports take_damage()).
        - Returns True if the attack happened, otherwise False.
        """

        if not self.is_alive:
            return False

        if not self._spend_stamina(self.ATTACK_COST):
            return False

        #only deal damage if the target supports take_damage()
        if hasattr(target, "take_damage"):
            target.take_damage(damage)  #Ignore type checker: target may not define take_damage

        # Carrying Thia
        def start_carrying_thia(self, thia: "Thia") -> bool:
            """
            Start carrying Thia.

            - Uses stamina (START_CARRY_COST).
            - Marks Thia as being carried, so moving costs more.
            - Thia stays in the same cell as the Predator.

            Returns:
                True if carrying started, otherwise False.
            """

            if self.carrying_thia:
                return True  # already carrying or ifnothing to do

            if not self.is_alive:
                return False

            if not self._spend_stamina(self.START_CARRY_COST):
                return False

            self.carrying_thia = True
            self.carried_thia = thia
            thia.position = self.position
            return True

        def stop_carrying_thia(self) -> None:
            """
            Stop carrying Thia.Thia remains at the Predator's current position.
            """
            self.carrying_thia = False
            self.carried_thia = None



     # Carrying Thia
     def start_carrying_thia(self, thia: "Thia") -> bool:
            """
            Start carrying Thia.

            - Uses stamina (START_CARRY_COST).
            - Marks Thia as being carried, so moving costs more.
            - Thia stays in the same cell as the Predator.

            Returns:
                True if carrying started, otherwise False.
            """

            if self.carrying_thia:
                return True  # already carrying or ifnothing to do

            if not self.is_alive:
                return False

            if not self._spend_stamina(self.START_CARRY_COST):
                return False

            self.carrying_thia = True
            self.carried_thia = thia
            thia.position = self.position
            return True

        def stop_carrying_thia(self) -> None:
            """
            Stop carrying Thia.Thia remains at the Predator's current position.
            """
            self.carrying_thia = False
            self.carried_thia = None

            # Predator roles

    class Dek(PredatorAgent):
        """
        Dek is the main Predator (player-controlled agent).
        - Moves to adjacent cells.
        - Can attack creatures and clan members.
        - Can collect trophies to gain strength and honor.
        - Can carry Thia, which makes movement cost more stamina.
        """

        def __init__(self, position: GridPosition) -> None:
            super().__init__(name="Dek", position=position)

        def collect_trophy(self, honour_gain: int = 2, stamina_gain: int = 5) -> None:
            """
            Claim a trophy after a hunt or victory.
            This increases honor and may also restore some stamina.
            """

            self.gain_honour(honour_gain)
            self.restore_stamina(stamina_gain)

    class Father(PredatorAgent):
        """
        Dek’s father is a powerful Predator who enforces the clan code.
        In the full system,he can:
        - patrol,
        - pursue Dek,
        - challenge Dek,
        - approve or reject Dek’s actions based on the Yautja Clan Code.
        """

        def __init__(self, position: GridPosition) -> None:
            super().__init__(name="Father", position=position)
            # Expectation of Dek's honour level; simple heuristic.
            self.expected_min_honour: int = 0

        def approves_dek_action(self, dek: Dek) -> bool:
            """
            Temporary rule: approve Dek only if his honor is above a set threshold.
            Later,replace this with a full Yautja Clan Code check using an HonourSystem.
            """

            return dek.stats.honour >= self.expected_min_honour

    class Brother(PredatorAgent):
        """
        Dek's brother:rival or ally.

        Can:
        - patrol,
        - pursue Dek if his honor drops too low,
        - challenge Dek.
        """

        def __init__(self, position: GridPosition) -> None:
            super().__init__(name="Brother", position=position)
            self.challenge_honour_threshold: int = -5

        def should_challenge_dek(self, dek: Dek) -> bool:
            """
            Decide whether to challenge Dek based on his honor.
            If Dek’s honor is below a set threshold, the brother becomes hostile.
            """

            return dek.stats.honour < self.challenge_honour_threshold

    class ClanMember(PredatorAgent):
        """
        Generic clan member.

        Used to populate patrol routes, trials, and encounters.
        """

        def __init__(self, name: str, position: GridPosition) -> None:
            super().__init__(name=name, position=position)











