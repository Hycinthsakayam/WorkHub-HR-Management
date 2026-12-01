"""TimesheetService - implements ITimesheetService (timesheets and payroll inputs)."""

from __future__ import annotations

import calendar
from datetime import date
from decimal import Decimal
from typing import Any

from dao.base_service import BaseService
from dao.interfaces import IEmployeeDao, ITimesheetDao, ITimesheetService
from dao.payroll_calculator import PayrollCalculator
from entity import PayrollRecord, Timesheet
from entity.timesheet import MAX_HOURS_PER_DAY
from exception import EmployeeNotFoundError, InvalidTimesheetError


class TimesheetService(BaseService, ITimesheetService):
    connection: Any = None

    def __init__(
        self,
        timesheet_dao: ITimesheetDao | None = None,
        employee_dao: IEmployeeDao | None = None,
        connection: Any = None,
    ) -> None:
        super().__init__(connection)
        if timesheet_dao is None or employee_dao is None:
            from dao.sql import EmployeeDao, TimesheetDao
            timesheet_dao = timesheet_dao or TimesheetDao(self._db)
            employee_dao = employee_dao or EmployeeDao(self._db)
        self._timesheet_dao: ITimesheetDao = timesheet_dao
        self._employee_dao: IEmployeeDao = employee_dao

    # ---------------------------------------------------------------- helpers
    def _ensure_employee(self, employee_id: int | None):  # noqa: ANN202
        employee = self._employee_dao.find_by_id(employee_id) if employee_id is not None else None
        if employee is None:
            raise EmployeeNotFoundError(employee_id)
        return employee

    def _ensure_daily_total(self, timesheet: Timesheet) -> None:
        same_day = self._timesheet_dao.find_by_employee_and_date(timesheet.employee_id, timesheet.work_date)
        already = sum((t.hours_worked for t in same_day if t.timesheet_id != timesheet.timesheet_id),
                      Decimal("0"))
        if already + timesheet.hours_worked > MAX_HOURS_PER_DAY:
            raise InvalidTimesheetError(
                f"Employee #{timesheet.employee_id} already has {already} h on {timesheet.work_date}; "
                f"adding {timesheet.hours_worked} h would exceed 24 h for a single day."
            )

    # ------------------------------------------------------------------ CRUD
    def get_timesheet_by_id(self, timesheet_id: int) -> Timesheet:
        with self._unit_of_work("load the timesheet"):
            return self._require(self._timesheet_dao.find_by_id(timesheet_id), "Timesheet", timesheet_id)

    def get_all_timesheets(self) -> list[Timesheet]:
        with self._unit_of_work("list timesheets"):
            return self._timesheet_dao.find_all()

    def add_timesheet(self, timesheet_data: Timesheet) -> int:
        return self.submit(timesheet_data)

    def update_timesheet(self, timesheet_data: Timesheet) -> Timesheet:
        timesheet_data.validate()
        with self._unit_of_work("update the timesheet"):
            self._require(self._timesheet_dao.find_by_id(timesheet_data.timesheet_id),
                          "Timesheet", timesheet_data.timesheet_id)
            self._ensure_employee(timesheet_data.employee_id)
            self._ensure_daily_total(timesheet_data)
            self._timesheet_dao.update(timesheet_data)
            return timesheet_data

    def delete_timesheet(self, timesheet_id: int) -> bool:
        with self._unit_of_work("delete the timesheet"):
            self._require(self._timesheet_dao.find_by_id(timesheet_id), "Timesheet", timesheet_id)
            return self._timesheet_dao.delete(timesheet_id)

    # ---------------------------------------------------------- domain ops
    def submit(self, timesheet: Timesheet) -> int:
        timesheet.validate()            # InvalidTimesheetError - rejected before any DAO call
        with self._unit_of_work("submit the timesheet"):
            self._ensure_employee(timesheet.employee_id)
            self._ensure_daily_total(timesheet)
            new_id = self._timesheet_dao.insert(timesheet)
            timesheet.timesheet_id = new_id
            return new_id

    def get_timesheets_for_period(self, start: date, end: date) -> list[Timesheet]:
        with self._unit_of_work("load timesheets"):
            return self._timesheet_dao.find_by_period(start, end)

    def calculate_payroll(self, employee_id: int, year: int, month: int) -> PayrollRecord:
        with self._unit_of_work("calculate payroll"):
            employee = self._ensure_employee(employee_id)
            first = date(year, month, 1)
            last = date(year, month, calendar.monthrange(year, month)[1])
            timesheets = self._timesheet_dao.find_by_employee(employee_id, first, last)
            return PayrollCalculator.calculate(employee, timesheets, year, month)
