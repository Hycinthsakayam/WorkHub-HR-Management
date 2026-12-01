"""SQL Server DAO for the Plant table."""

from __future__ import annotations

from typing import Any

from dao.interfaces.dao_contracts import IPlantDao
from dao.sql.base_sql_dao import BaseSqlDao
from entity import Plant


class PlantDao(BaseSqlDao[Plant], IPlantDao):
    TABLE = "Plant"
    ID_COLUMN = "PlantID"
    COLUMNS = ("PlantName", "City")

    def _to_entity(self, row: Any) -> Plant:
        return Plant(plant_id=row[0], plant_name=row[1], city=row[2])

    def _to_params(self, entity: Plant) -> tuple[Any, ...]:
        return (entity.plant_name, entity.city)

    def _get_id(self, entity: Plant) -> int | None:
        return entity.plant_id

    def count_departments(self, plant_id: int) -> int:
        return int(self._db.execute_scalar(
            "SELECT COUNT(*) FROM dbo.Department WHERE PlantID = ?", (plant_id,)))
