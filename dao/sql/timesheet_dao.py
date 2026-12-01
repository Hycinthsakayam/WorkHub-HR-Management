"""SQL Server DAO for the Timesheet table."""

from __future__ import annotations

from datetime import date
from typing import Any

from dao.interfaces.dao_contracts import ITimesheetDao
from dao.sql.base_sql_dao import BaseSqlDao
from entity import Timesheet


class TimesheetDao(BaseSqlDao[Timesheet], ITimesheetDao):
    TABLE = "Timesheet"
    ID_COLUMN = "TimesheetID"
    COLUMNS = ("EmployeeID", "WorkDate", "HoursWorked", "OvertimeHours")

    def _to_entity(self, row: Any) -> Timesheet:
        return Timesheet(timesheet_id=row[0], employee_id=row[1], work_date=row[2],
                         hours_worked=row[3], overtime_hours=row[4])

    def _to_params(self, entity: Timesheet) -> tuple[Any, ...]:
        return (entity.employee_id, entity.work_date, entity.hours_worked, entity.overtime_hours)

    def _get_id(self, entity: Timesheet) -> int | None:
        return entity.timesheet_id

    def find_by_employee(self, employee_id: int, start: date | None = None,
                         end: date | None = None) -> list[Timesheet]:
        where, params = "EmployeeID = ?", [employee_id]
        if start is not None:
            where += " AND WorkDate >= ?"
            params.append(start)
        if end is not None:
            where += " AND WorkDate <= ?"
            params.append(end)
        return self._find_where(where, tuple(params), "WorkDate")

    def find_by_employee_and_date(self, employee_id: int, work_date: date) -> list[Timesheet]:
        return self._find_where("EmployeeID = ? AND WorkDate = ?", (employee_id, work_date))

    def find_by_period(self, start: date, end: date) -> list[Timesheet]:
        return self._find_where("WorkDate >= ? AND WorkDate <= ?", (start, end), "EmployeeID, WorkDate")
