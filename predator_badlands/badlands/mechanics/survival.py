from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Any, Dict, List, Optional, Protocol, Tuple

import random

from badlands.grid import ToroidalGrid, GridPosition, CellType



#protocols(duck typing contracts) so this works with Predator +Thia


class HasPosition(Protocol):
    name: str
    position: GridPosition


class HasHealth(Protocol):
    def take_damage(self, amount: int) -> None: ...


class HasStamina(Protocol):
    #predatorAgent has _spend_stamina, also expose spend_stamina().
    def _spend_stamina(self, amount: int) -> bool: ...
    def restore_stamina(self, amount: int) -> None: ...


class HasEnergy(Protocol):
    # SyntheticAndroid has _spend_energy.
    def _spend_energy(self, amount: int) -> bool: ...
    def restore_energy(self, amount: int) -> None: ...



#hazard types
class HazardType(Enum):
    TRAP = auto()
    HOSTILE_TERRAIN = auto()
    WEATHER = auto()


@dataclass(frozen=True)
class HazardEffect:
    """
    A hazard effect that costs stamina and energy and/or deals damage.
    engine applies it by SurvivalSystem.apply_hazard_effect().
    """
    hazard_type: HazardType
    stamina_or_energy_cost: int = 0
    damage: int = 0
    notes: str = ""


class WeatherType(Enum):
    """
    global weather state affecting survival costs.
    """
    CLEAR = auto()
    ACID_RAIN = auto()
    SANDSTORM = auto()
    EXTREME_COLD = auto()


@dataclass
class WeatherState:
    """
    Global weather affecting movement and survival.
    engine sets the current weather each step/run.
    """
    weather_type: WeatherType = WeatherType.CLEAR
    extra_move_cost: int = 0          #stamina/energy added to movement
    periodic_damage: int = 0          #damage per step for exposed agents
    notes: str = ""


#resource types
class ResourceType(Enum):
    """
    Rare resources.
    """
    WEAPON_UPGRADE = auto()
    MEDKIT = auto()
    ENERGY_CELL = auto()
    THIA_REPAIR_PART = auto()
    TROPHY = auto()  #thiscan link to honor later


@dataclass(frozen=True)
class ResourceItem:
    """
    A collectible resource item that can restore and upgrade or repair.
    items generic;the engine decides which agents can use them.
    """
    resource_type: ResourceType
    rarity_weight: int = 1  # higher = more likely to spawn
    stamina_restore: int = 0
    energy_restore: int = 0
    health_restore: int = 0
    notes: str = ""


@dataclass
class Inventory:
    """
    inventory using counts per ResourceType.
    """
    counts: Dict[ResourceType, int] = field(default_factory=dict)

    def add(self, item_type: ResourceType, amount: int = 1) -> None:
        self.counts[item_type] = self.counts.get(item_type, 0) + max(0, amount)

    def has(self, item_type: ResourceType, amount: int = 1) -> bool:
        return self.counts.get(item_type, 0) >= amount

    def consume(self, item_type: ResourceType, amount: int = 1) -> bool:
        if not self.has(item_type, amount):
            return False
        self.counts[item_type] -= amount
        return True


#survival system
class SurvivalSystem:
    """
    Survival & Resource Constraints
    """

    def __init__(self, seed: Optional[int] = None) -> None:
        self._rng = random.Random(seed)

        #(rarity controlled by weights)
        # I can change these numbers later to make the resources rarer or more impactful.
        self.resource_catalogue: List[ResourceItem] = [
            ResourceItem(
                resource_type=ResourceType.MEDKIT,
                rarity_weight=2,
                health_restore=25,
                notes="Restores health.",
            ),
            ResourceItem(
                resource_type=ResourceType.ENERGY_CELL,
                rarity_weight=3,
                energy_restore=25,
                notes="Restores synthetic energy.",
            ),
            ResourceItem(
                resource_type=ResourceType.THIA_REPAIR_PART,
                rarity_weight=1,
                notes="Used to repair/maintain Thia.",
            ),
            ResourceItem(
                resource_type=ResourceType.WEAPON_UPGRADE,
                rarity_weight=1,
                notes="Improves Predator combat capability (engine applies).",
            ),
        ]

#core costs
    def apply_movement_cost(
            self,
            agent: Any,
            base_cost: int,
            carrying_extra_cost: int = 0,
            weather: Optional[WeatherState] = None,
    ) -> bool:
        """
        Apply stamina/energy cost to move.
        Returns True if the agent had enough stamina or energy to pay the cost.
        If False the engine may block movement.
        """
        total = max(0, base_cost) + max(0, carrying_extra_cost)
        if weather is not None:
            total += max(0, weather.extra_move_cost)

        return self._spend(agent, total)

    def apply_combat_cost(self, agent: Any, cost: int) -> bool:
        """
        Apply stamina/energy cost to fight.
        """
        return self._spend(agent, max(0, cost))

    def apply_hazard_effect(self, agent: Any, effect: HazardEffect) -> None:
        """
        Applying hazard:cost stamina/energy and possibly deal damage.
        """
        if effect.stamina_or_energy_cost > 0:
            self._spend(agent, effect.stamina_or_energy_cost)

        if effect.damage > 0 and hasattr(agent, "take_damage"):
            agent.take_damage(effect.damage)


#hazards from environment
    def hazards_on_enter(self, grid: ToroidalGrid, position: GridPosition, weather: Optional[WeatherState] = None) -> \
    List[HazardEffect]:
        """
         Hazards when an agent enters a cell.
        -TRAPs cells cause damage + stamina/energy cost.
        -HOSTILE_TERRAIN not modeled as a separate CellType in your grid,
        so you can represent it as TRAP too, or place a hazard object.
        -WEATHER is global.
        """
        effects: List[HazardEffect] = []
        cell = grid.get_cell(position)

        if cell.cell_type == CellType.TRAP:
            effects.append(
                HazardEffect(
                    hazard_type=HazardType.TRAP,
                    stamina_or_energy_cost=2,
                    damage=8,
                    notes="Trap triggered.",
                )
            )

        #treat some terrain as hostile if you later i can add like {"hazard":"HOSTILE_TERRAIN"}
        for obj in cell.occupants:
            if isinstance(obj, dict) and obj.get("hazard") == "HOSTILE_TERRAIN":
                effects.append(
                    HazardEffect(
                        hazard_type=HazardType.HOSTILE_TERRAIN,
                        stamina_or_energy_cost=int(obj.get("cost", 2)),
                        damage=int(obj.get("damage", 2)),
                        notes="Hostile terrain drains resources.",
                    )
                )

        # Global weather effects
        if weather is not None and weather.weather_type != WeatherType.CLEAR:
            #entry penalty: small drain,handled separately
            effects.append(
                HazardEffect(
                    hazard_type=HazardType.WEATHER,
                    stamina_or_energy_cost=1,
                    damage=0,
                    notes=weather.notes or f"Weather effect: {weather.weather_type.name}",
                )
            )

        return effects

    def periodic_weather_damage(self, agent: Any, weather: Optional[WeatherState]) -> None:
        """
        per step damage due to severe weather.
        """
        if weather is None:
            return
        if weather.periodic_damage <= 0:
            return
        if hasattr(agent, "take_damage"):
            agent.take_damage(weather.periodic_damage)





#resource spawning and usage
    def spawn_resources(self, grid: ToroidalGrid, count: int) -> int:
        """
        Spawn a limited number of resource items on EMPTY cells.
        Returns number actually placed (may be <count if grid is full).
        """
        placed = 0
        for _ in range(max(0, count)):
            pos = grid.random_empty_position()
            if pos is None:
                break
            item = self._choose_resource_item()
            cell = grid.get_cell(pos)
            cell.cell_type = CellType.RESOURCE
            cell.occupants.append(item)
            placed += 1
        return placed

    def pickup_resources(self, grid: ToroidalGrid, position: GridPosition, inventory: Inventory) -> List[ResourceItem]:
        """
        Pick up resource items from a RESOURCE cell into an Inventory.
        Returns the list of ResourceItem objects picked up.
        """
        cell = grid.get_cell(position)
        if cell.cell_type != CellType.RESOURCE:
            return []

        picked: List[ResourceItem] = []
        remaining: List[Any] = []

        for obj in cell.occupants:
            if isinstance(obj, ResourceItem):
                picked.append(obj)
                inventory.add(obj.resource_type, 1)
            else:
                remaining.append(obj)

        cell.occupants = remaining

        #if no more resource items remains,change cell to EMPTY
        if not any(isinstance(o, ResourceItem) for o in cell.occupants) and not cell.occupants:
            cell.cell_type = CellType.EMPTY

        return picked


#using resources
    def use_medkit(self, agent: Any, inventory: Inventory) -> bool:
        """
        Use a medkit to restore health (Predators or synthetics).
        """
        if not inventory.consume(ResourceType.MEDKIT, 1):
            return False
        if hasattr(agent, "heal"):
            agent.heal(25)
            return True
        #If agent doesn't have heal(), fall back to take_damage negative not allowed; so do nothing.
        return False

    def use_energy_cell(self, agent: Any, inventory: Inventory) -> bool:
        """
        Use an energy cell to restore synthetic energy or stamina.
        """
        if not inventory.consume(ResourceType.ENERGY_CELL, 1):
            return False

        if hasattr(agent, "restore_energy"):
            agent.restore_energy(25)
            return True
        if hasattr(agent, "restore_stamina"):
            agent.restore_stamina(10)
            return True

        return False

    def repair_thia(self, thia: Any, inventory: Inventory) -> bool:
        """
        Repair/maintain Thia using THIA_REPAIR_PART.
        i can upgrade this later for more complex effects.
        """
        if not inventory.consume(ResourceType.THIA_REPAIR_PART, 1):
            return False

        #restore energy or health a bit as a simple “maintenance” effect.
        if hasattr(thia, "restore_energy"):
            thia.restore_energy(15)
        if hasattr(thia, "take_damage"):
            #if negative damage isn't safe, so only heal if method exists
            pass
        if hasattr(thia, "stats"):
            #If your SyntheticStats has .functional than restore it when repaired
            if getattr(thia.stats, "health", 0) > 0:
                setattr(thia.stats, "functional", True)
        return True

#internal
    def _choose_resource_item(self) -> ResourceItem:
        weights = [max(1, r.rarity_weight) for r in self.resource_catalogue]
        return self._rng.choices(self.resource_catalogue, weights=weights, k=1)[0]

    def _spend(self, agent: Any, amount: int) -> bool:
        """
        Spend stamina or energy depending on the agent type.

        PredatorAgent:has _spend_stamina()
        SyntheticAndroid:has _spend_energy()
        """
        if amount <= 0:
            return True

        if hasattr(agent, "_spend_stamina"):
            return agent._spend_stamina(amount)
        if hasattr(agent, "_spend_energy"):
            return agent._spend_energy(amount)

        #Ifthe  agent doesn't change either,fail safely
        return False


