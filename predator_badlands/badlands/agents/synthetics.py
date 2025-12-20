from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto
from typing import Any, Optional, Dict, List, Tuple

from badlands.agents.base import BaseAgent, AgentState
from badlands.grid import GridPosition, ToroidalGrid, CellType


class SyntheticObjective(Enum):
    """
    High-level goals for synthetics (Thia) in the Badlands simulation.
    These objectives let you model others oppose or support Thia.
    """
    SUPPORT_DEK = auto()
    PROTECT_THIA = auto()
    CAPTURE_THIA = auto()
    ELIMINATE_PREDATORS = auto()
    SURVIVE = auto()



@dataclass
class SyntheticStats:
    """
    Core attributes for Synthetic.

    We treat 'energy' as their stamina equivalent.
    """
    max_health: int = 100
    max_energy: int = 100
    health: int = 100
    energy: int = 100
    functional: bool = True


@dataclass
class ReconReport:
    """
    Result of information gathered.

    Each entry: (position, cell_type)
    """
    scanned: List[Tuple[GridPosition, CellType]]
    notes: List[str]


class SyntheticAndroid(BaseAgent):
    """
    Base class for Weyland Yutani synthetics.

    - Uses energy (not stamina).
    - Some synthetics may not be able to move on their own.
    """

    BASE_RECON_COST: int = 3
    BASE_KNOWLEDGE_COST: int = 2
    BASE_SUPPORT_COST: int = 4
    BASE_MOVE_COST: int = 1

    def __init__(
        self,
        name: str,
        position: GridPosition,
        objective: SyntheticObjective = SyntheticObjective.SURVIVE,
    ) -> None:
        super().__init__(name=name, position=position)
        self.stats = SyntheticStats()
        self.objective = objective

        # Movement capability
        self.can_move_independently: bool = True
        self.supported_by: Optional[str] = None




    #state and resources
    def to_state(self) -> AgentState:
        """
        For uniform logging, we map:
        - stamina <- energy
        - honour <- 0 (not applicable)
        """
        return AgentState(
            name=self.name,
            health=self.stats.health,
            stamina=self.stats.energy,
            honour=0,
            position=self.position,
        )

    @property
    def is_functional(self) -> bool:
        return self.stats.functional and self.stats.health > 0

    def _spend_energy(self, amount: int) -> bool:
        if amount <= 0:
            return True
        if self.stats.energy < amount:
            return False
        self.stats.energy -= amount
        return True

    def take_damage(self, amount: int) -> None:
        self.stats.health = max(0, self.stats.health - max(0, amount))
        if self.stats.health == 0:
            self.stats.functional = False

    def restore_energy(self, amount: int) -> None:
        self.stats.energy = min(self.stats.max_energy, self.stats.energy + max(0, amount))


    #support like carrying hooks
    def set_supported_by(self, supporter_name: str) -> None:
        """
        Mark the synthetic as support like carried by Dek.
        """
        self.supported_by = supporter_name

    def clear_support(self) -> None:
        self.supported_by = None



    #movement if its restricted
    def move(self, grid: ToroidalGrid, new_position: GridPosition) -> bool:
        """
        Move the synthetic.

        If it can’t move by itself and has no support, the move fails.
        (Meets:“may be unable to move without support.”)
        """

        if not self.is_functional:
            return False

        if not self.can_move_independently and self.supported_by is None:
            return False

        if not self._spend_energy(self.BASE_MOVE_COST):
            return False

        self.position = grid.wrap_position(new_position)
        return True



    #abilities like recon or combat support
    def provide_knowledge(
            self,
            grid: ToroidalGrid,
            suspected_adversary: Optional[GridPosition] = None,
            warning_radius: int = 4,
    ) -> Dict[str, Any]:
        """
        Provide clues:
        - warns if the adversary may be nearby
        - gives terrain hints traps/resources in a small area.

        Returns a dict for logging or display.
        """

        if not self.is_functional:
            return {"ok": False, "reason": "non_functional"}

        if not self._spend_energy(self.BASE_KNOWLEDGE_COST):
            return {"ok": False, "reason": "low_energy"}

        info: Dict[str, Any] = {"ok": True, "warnings": [], "hints": {}}


        #simple local scan as clue
        trap_count = 0
        resource_count = 0
        wildlife_count = 0

        for dx in range(-2, 3):
            for dy in range(-2, 3):
                pos = grid.wrap_position(GridPosition(self.position.x + dx, self.position.y + dy))
                cell = grid.get_cell(pos)
                if cell.cell_type == CellType.TRAP:
                    trap_count += 1
                elif cell.cell_type == CellType.RESOURCE:
                    resource_count += 1
                elif cell.cell_type == CellType.WILDLIFE:
                    wildlife_count += 1

        info["hints"] = {
            "local_traps": trap_count,
            "local_resources": resource_count,
            "local_wildlife": wildlife_count,
        }


        #warn if adversary is nearby
        if suspected_adversary is not None:
            adv = grid.wrap_position(suspected_adversary)
            dist = self._toroidal_manhattan_distance(grid, self.position, adv)
            if dist <= warning_radius:
                info["warnings"].append("Adversary proximity warning: movement advised with caution.")

        return info

    def recon(self, grid: ToroidalGrid, radius: int = 2) -> ReconReport:
        """
        Scouting ability.

        Scans a square area around the current position and returns the cell types.
        """
        if not self.is_functional:
            return ReconReport(scanned=[], notes=["Recon failed: non-functional."])

        if not self._spend_energy(self.BASE_RECON_COST):
            return ReconReport(scanned=[], notes=["Recon failed: low energy."])

        scanned: List[Tuple[GridPosition, CellType]] = []
        notes: List[str] = []

        for dx in range(-radius, radius + 1):
            for dy in range(-radius, radius + 1):
                pos = grid.wrap_position(GridPosition(self.position.x + dx, self.position.y + dy))
                cell = grid.get_cell(pos)
                scanned.append((pos, cell.cell_type))

        notes.append(f"Recon scan complete (radius={radius}).")
        return ReconReport(scanned=scanned, notes=notes)



    def support_combat_indirectly(self) -> Dict[str, Any]:
        """
        Indirect combat support.

        This does not deal damage directly it provides an 'assist effect'
        your engine can apply.

        Returns a dict so your combat can use it.
        """
        if not self.is_functional:
            return {"ok": False, "reason": "non_functional"}

        if not self._spend_energy(self.BASE_SUPPORT_COST):
            return {"ok": False, "reason": "low_energy"}

        # Simple support effect.
        return {
            "ok": True,
            "effect": "TARGET_MARKED",
            "damage_bonus": 3,
        }



    #utilities
    @staticmethod
    def _toroidal_manhattan_distance(grid: ToroidalGrid, a: GridPosition, b: GridPosition) -> int:
        """
        Toroidal
        Useful for warnings and simple ai.
        """
        dx = abs(a.x - b.x)
        dy = abs(a.y - b.y)
        dx = min(dx, grid.width - dx)
        dy = min(dy, grid.height - dy)
        return dx + dy


class Thia(SyntheticAndroid):
    """
    Thia:damaged Weyland-Yutani synthetic.

    -damaged
    -may be unable to move without support,default,cannot
    -can provide knowledge clues recon if able and combat support
    """

    def __init__(self, position: GridPosition) -> None:
        super().__init__(
            name="Thia",
            position=position,
            objective=SyntheticObjective.SURVIVE,
        )
        self.damaged: bool = True
        self.missing_limbs: List[str] = ["left_arm", "right_leg"]
        self.can_move_independently = False


class AllySynthetic(SyntheticAndroid):
    """
    A synthetic that supports Thia/Dek
    """

    def __init__(self, name: str, position: GridPosition) -> None:
        super().__init__(name=name, position=position, objective=SyntheticObjective.SUPPORT_DEK)


class HostileSynthetic(SyntheticAndroid):
    """
    A synthetic with different goals
    """

    def __init__(self, name: str, position: GridPosition) -> None:
        super().__init__(name=name, position=position, objective=SyntheticObjective.CAPTURE_THIA)









