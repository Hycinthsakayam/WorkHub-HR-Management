"""Timesheet entity."""

from __future__ import annotations

from datetime import date
from decimal import Decimal, InvalidOperation

from entity.base_entity import BaseEntity
from entity.employee import Employee
from exception import InvalidTimesheetError

MAX_HOURS_PER_DAY = Decimal("24")


def _hours(value: object, field_name: str) -> Decimal:
    try:
        return value if isinstance(value, Decimal) else Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise InvalidTimesheetError(f"{field_name} must be a number, got {value!r}.") from exc


class Timesheet(BaseEntity):
    """Hours worked by one employee on one day (many-to-one with Employee).

    Business rule: HoursWorked must be between 0 and 24 for a single day.
    """

    def __init__(
        self,
        timesheet_id: int | None = None,
        employee: Employee | None = None,
        work_date: date | None = None,
        hours_worked: Decimal | float | int | str = Decimal("0"),
        overtime_hours: Decimal | float | int | str = Decimal("0"),
        employee_id: int | None = None,
    ) -> None:
        self._timesheet_id = timesheet_id
        self._employee: Employee | None = employee
        self._employee_id = employee.employee_id if employee is not None else employee_id
        self._work_date = work_date or date.today()
        self._hours_worked = Decimal("0")
        self._overtime_hours = Decimal("0")
        self.hours_worked = hours_worked          # validated setters
        self.overtime_hours = overtime_hours

    @property
    def entity_id(self) -> int | None:
        return self._timesheet_id

    @property
    def timesheet_id(self) -> int | None:
        return self._timesheet_id

    @timesheet_id.setter
    def timesheet_id(self, value: int | None) -> None:
        self._timesheet_id = value

    @property
    def employee(self) -> Employee | None:
        return self._employee

    @employee.setter
    def employee(self, value: Employee | None) -> None:
        self._employee = value
        if value is not None:
            self._employee_id = value.employee_id

    @property
    def employee_id(self) -> int | None:
        return self._employee.employee_id if self._employee is not None else self._employee_id

    @employee_id.setter
    def employee_id(self, value: int | None) -> None:
        if self._employee is not None and self._employee.employee_id != value:
            self._employee = None
        self._employee_id = value

    @property
    def work_date(self) -> date:
        return self._work_date

    @work_date.setter
    def work_date(self, value: date) -> None:
        if not isinstance(value, date):
            raise InvalidTimesheetError("Work date must be a date.")
        self._work_date = value

    @property
    def hours_worked(self) -> Decimal:
        return self._hours_worked

    @hours_worked.setter
    def hours_worked(self, value: Decimal | float | int | str) -> None:
        hours = _hours(value, "Hours worked")
        if hours < 0:
            raise InvalidTimesheetError(f"Hours worked cannot be negative (got {hours}).")
        if hours > MAX_HOURS_PER_DAY:
            raise InvalidTimesheetError(f"Hours worked cannot exceed 24 for a single day (got {hours}).")
        self._hours_worked = hours

    @property
    def overtime_hours(self) -> Decimal:
        return self._overtime_hours

    @overtime_hours.setter
    def overtime_hours(self, value: Decimal | float | int | str) -> None:
        hours = _hours(value, "Overtime hours")
        if hours < 0:
            raise InvalidTimesheetError(f"Overtime hours cannot be negative (got {hours}).")
        self._overtime_hours = hours

    @property
    def regular_hours(self) -> Decimal:
        return self._hours_worked - self._overtime_hours

    def validate_hours(self) -> None:
        """Re-validate all hour rules; raise InvalidTimesheetError on violation."""
        self.hours_worked = self._hours_worked
        self.overtime_hours = self._overtime_hours
        if self._overtime_hours > self._hours_worked:
            raise InvalidTimesheetError(
                f"Overtime hours ({self._overtime_hours}) cannot exceed hours worked ({self._hours_worked})."
            )

    def validate(self) -> None:
        if self.employee_id is None:
            raise InvalidTimesheetError("A timesheet must belong to an employee.")
        self.validate_hours()

    def describe(self) -> str:
        return (f"[Timesheet] #{self._timesheet_id} employee {self.employee_id} on {self._work_date}: "
                f"{self._hours_worked} h ({self._overtime_hours} h overtime)")

    def __repr__(self) -> str:
        return f"Timesheet(timesheet_id={self._timesheet_id!r}, employee_id={self.employee_id!r}, work_date={self._work_date!r})"
