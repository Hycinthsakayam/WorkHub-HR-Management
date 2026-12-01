"""PlantService - implements IPlantService."""

from __future__ import annotations

from typing import Any

from dao.base_service import BaseService
from dao.interfaces import IPlantDao, IPlantService
from entity import Plant
from exception import ValidationError


class PlantService(BaseService, IPlantService):
    connection: Any = None

    def __init__(self, plant_dao: IPlantDao | None = None, connection: Any = None) -> None:
        super().__init__(connection)
        if plant_dao is None:
            from dao.sql import PlantDao
            plant_dao = PlantDao(self._db)
        self._plant_dao: IPlantDao = plant_dao

    def get_plant_by_id(self, plant_id: int) -> Plant:
        with self._unit_of_work("load the plant"):
            return self._require(self._plant_dao.find_by_id(plant_id), "Plant", plant_id)

    def get_all_plants(self) -> list[Plant]:
        with self._unit_of_work("list plants"):
            return self._plant_dao.find_all()

    def add_plant(self, plant_data: Plant) -> int:
        plant_data.validate()
        with self._unit_of_work("add the plant"):
            new_id = self._plant_dao.insert(plant_data)
            plant_data.plant_id = new_id
            return new_id

    def update_plant(self, plant_data: Plant) -> Plant:
        plant_data.validate()
        with self._unit_of_work("update the plant"):
            self._require(self._plant_dao.find_by_id(plant_data.plant_id), "Plant", plant_data.plant_id)
            self._plant_dao.update(plant_data)
            return plant_data

    def delete_plant(self, plant_id: int) -> bool:
        with self._unit_of_work("delete the plant"):
            self._require(self._plant_dao.find_by_id(plant_id), "Plant", plant_id)
            departments = self._plant_dao.count_departments(plant_id)
            if departments:
                raise ValidationError(
                    f"Plant #{plant_id} still has {departments} department(s); move or delete them first.")
            return self._plant_dao.delete(plant_id)
