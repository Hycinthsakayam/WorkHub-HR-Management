"""IPlantService - contract for plant operations."""

from __future__ import annotations

from abc import ABC, abstractmethod

from entity import Plant


class IPlantService(ABC):
    # ------------------------------------------------------------- CRUD (5)
    @abstractmethod
    def get_plant_by_id(self, plant_id: int) -> Plant: ...

    @abstractmethod
    def get_all_plants(self) -> list[Plant]: ...

    @abstractmethod
    def add_plant(self, plant_data: Plant) -> int: ...

    @abstractmethod
    def update_plant(self, plant_data: Plant) -> Plant: ...

    @abstractmethod
    def delete_plant(self, plant_id: int) -> bool: ...
