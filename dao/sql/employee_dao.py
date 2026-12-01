"""SQL Server DAO for the Employee table."""

from __future__ import annotations

from typing import Any

from dao.interfaces.dao_contracts import IEmployeeDao
from dao.sql.base_sql_dao import BaseSqlDao
from entity import Employee, Manager


class EmployeeDao(BaseSqlDao[Employee], IEmployeeDao):
    TABLE = "Employee"
    ID_COLUMN = "EmployeeID"
    COLUMNS = ("FirstName", "LastName", "Email", "DepartmentID", "ManagerID", "HireDate", "Salary")

    @property
    def _select(self) -> str:
        # IsManager lets the mapper build a Manager object for anyone with reports.
        return (
            "SELECT e.EmployeeID, e.FirstName, e.LastName, e.Email, e.DepartmentID, e.ManagerID, "
            "e.HireDate, e.Salary, "
            "CASE WHEN EXISTS (SELECT 1 FROM dbo.Employee AS r WHERE r.ManagerID = e.EmployeeID) "
            "THEN 1 ELSE 0 END AS IsManager "
            "FROM dbo.Employee AS e"
        )

    def _to_entity(self, row: Any) -> Employee:
        cls = Manager if row[8] else Employee
        return cls(employee_id=row[0], first_name=row[1], last_name=row[2], email=row[3],
                   department_id=row[4], manager_id=row[5], hire_date=row[6], salary=row[7])

    def _to_params(self, entity: Employee) -> tuple[Any, ...]:
        return (entity.first_name, entity.last_name, entity.email, entity.department_id,
                entity.manager_id, entity.hire_date, entity.salary)

    def _get_id(self, entity: Employee) -> int | None:
        return entity.employee_id

    def find_by_id(self, entity_id: int) -> Employee | None:
        row = self._db.fetch_one(f"{self._select} WHERE e.EmployeeID = ?", (entity_id,))
        return None if row is None else self._to_entity(row)

    def find_all(self) -> list[Employee]:
        return [self._to_entity(r) for r in self._db.fetch_all(f"{self._select} ORDER BY e.EmployeeID")]

    def find_by_email(self, email: str) -> Employee | None:
        rows = self._find_where("e.Email = ?", (email,), "e.EmployeeID")
        return rows[0] if rows else None

    def find_direct_reports(self, manager_id: int) -> list[Employee]:
        return self._find_where("e.ManagerID = ?", (manager_id,), "e.EmployeeID")

    def find_by_department(self, department_id: int) -> list[Employee]:
        return self._find_where("e.DepartmentID = ?", (department_id,), "e.EmployeeID")

    def update_manager(self, employee_id: int, manager_id: int | None) -> bool:
        return self._db.execute(
            "UPDATE dbo.Employee SET ManagerID = ? WHERE EmployeeID = ?", (manager_id, employee_id)) > 0

    def clear_manager_for_reports(self, manager_id: int) -> int:
        return self._db.execute("UPDATE dbo.Employee SET ManagerID = NULL WHERE ManagerID = ?", (manager_id,))
