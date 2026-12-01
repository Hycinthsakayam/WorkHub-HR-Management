"""SQL Server DAO for the Department table."""

from __future__ import annotations

from typing import Any

from dao.interfaces.dao_contracts import IDepartmentDao
from dao.sql.base_sql_dao import BaseSqlDao
from entity import Department


class DepartmentDao(BaseSqlDao[Department], IDepartmentDao):
    TABLE = "Department"
    ID_COLUMN = "DepartmentID"
    COLUMNS = ("DepartmentName", "PlantID")

    def _to_entity(self, row: Any) -> Department:
        return Department(department_id=row[0], department_name=row[1], plant_id=row[2])

    def _to_params(self, entity: Department) -> tuple[Any, ...]:
        return (entity.department_name, entity.plant_id)

    def _get_id(self, entity: Department) -> int | None:
        return entity.department_id

    def count_employees(self, department_id: int) -> int:
        return int(self._db.execute_scalar(
            "SELECT COUNT(*) FROM dbo.Employee WHERE DepartmentID = ?", (department_id,)))
