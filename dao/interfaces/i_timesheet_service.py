"""ITimesheetService - contract for timesheets and payroll inputs."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date

from entity import PayrollRecord, Timesheet


class ITimesheetService(ABC):
    # ------------------------------------------------------------- CRUD (5)
    @abstractmethod
    def get_timesheet_by_id(self, timesheet_id: int) -> Timesheet: ...

    @abstractmethod
    def get_all_timesheets(self) -> list[Timesheet]: ...

    @abstractmethod
    def add_timesheet(self, timesheet_data: Timesheet) -> int: ...

    @abstractmethod
    def update_timesheet(self, timesheet_data: Timesheet) -> Timesheet: ...

    @abstractmethod
    def delete_timesheet(self, timesheet_id: int) -> bool: ...

    # --------------------------------------------------- domain operations
    @abstractmethod
    def submit(self, timesheet: Timesheet) -> int:
        """Validate hours (0-24 per day, InvalidTimesheetError) and persist."""

    @abstractmethod
    def get_timesheets_for_period(self, start: date, end: date) -> list[Timesheet]: ...

    @abstractmethod
    def calculate_payroll(self, employee_id: int, year: int, month: int) -> PayrollRecord:
        """Aggregate the month's timesheets into an auditable PayrollRecord."""
