"""SQL Server DAO for the LeaveRequest table."""

from __future__ import annotations

from typing import Any

from dao.interfaces.dao_contracts import ILeaveRequestDao
from dao.sql.base_sql_dao import BaseSqlDao
from entity import LeaveRequest


class LeaveRequestDao(BaseSqlDao[LeaveRequest], ILeaveRequestDao):
    TABLE = "LeaveRequest"
    ID_COLUMN = "LeaveID"
    COLUMNS = ("EmployeeID", "LeaveType", "StartDate", "EndDate", "Status")

    def _to_entity(self, row: Any) -> LeaveRequest:
        return LeaveRequest(leave_id=row[0], employee_id=row[1], leave_type=row[2],
                            start_date=row[3], end_date=row[4], status=row[5])

    def _to_params(self, entity: LeaveRequest) -> tuple[Any, ...]:
        return (entity.employee_id, entity.leave_type, entity.start_date, entity.end_date, entity.status)

    def _get_id(self, entity: LeaveRequest) -> int | None:
        return entity.leave_id

    def find_by_employee(self, employee_id: int) -> list[LeaveRequest]:
        return self._find_where("EmployeeID = ?", (employee_id,), "StartDate")

    def find_by_status(self, status: str) -> list[LeaveRequest]:
        return self._find_where("Status = ?", (status,), "StartDate")
