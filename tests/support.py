"""Shared test helpers: entity builders and mocked DAO interfaces (no real database)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from unittest.mock import MagicMock

from dao.interfaces import (
    IEmployeeDao,
    ILeaveRequestDao,
    IPerformanceReviewDao,
    ITimesheetDao,
)
from entity import Employee, LeaveRequest, Manager, PerformanceReview, Timesheet


def make_employee(employee_id: int, manager_id: int | None = None, department_id: int = 1,
                  salary: str = "600000", cls: type[Employee] = Employee) -> Employee:
    return cls(employee_id=employee_id, first_name=f"First{employee_id}", last_name=f"Last{employee_id}",
               email=f"emp{employee_id}@ferrovia.com", department_id=department_id,
               manager_id=manager_id, hire_date=date(2020, 1, 1), salary=Decimal(salary))


def make_leave(leave_id: int | None, employee_id: int, start: date, end: date,
               status: str = "Pending", leave_type: str = "Annual") -> LeaveRequest:
    return LeaveRequest(leave_id=leave_id, employee_id=employee_id, leave_type=leave_type,
                        start_date=start, end_date=end, status=status)


def make_review(review_id: int | None, employee_id: int, review_date: date, rating: int = 4,
                reviewer_id: int | None = 4) -> PerformanceReview:
    return PerformanceReview(review_id=review_id, employee_id=employee_id, reviewer_id=reviewer_id,
                             review_date=review_date, rating=rating, comments="ok")


def make_timesheet(employee_id: int, work_date: date, hours: str, overtime: str = "0",
                   timesheet_id: int | None = None) -> Timesheet:
    return Timesheet(timesheet_id=timesheet_id, employee_id=employee_id, work_date=work_date,
                     hours_worked=Decimal(hours), overtime_hours=Decimal(overtime))


def mock_connection() -> MagicMock:
    """Stands in for a pyodbc connection; records commit / rollback calls."""
    return MagicMock(name="connection")


def mock_employee_dao(*employees: Employee) -> MagicMock:
    dao = MagicMock(spec=IEmployeeDao)
    by_id = {e.employee_id: e for e in employees}
    dao.find_by_id.side_effect = by_id.get
    dao.find_all.return_value = list(employees)
    dao.find_by_email.return_value = None
    dao.find_direct_reports.side_effect = lambda mid: [e for e in employees if e.manager_id == mid]
    return dao


def mock_leave_dao() -> MagicMock:
    return MagicMock(spec=ILeaveRequestDao)


def mock_timesheet_dao() -> MagicMock:
    dao = MagicMock(spec=ITimesheetDao)
    dao.find_by_employee_and_date.return_value = []
    return dao


def mock_review_dao() -> MagicMock:
    return MagicMock(spec=IPerformanceReviewDao)


__all__ = ["make_employee", "make_leave", "make_review", "make_timesheet", "mock_connection",
           "mock_employee_dao", "mock_leave_dao", "mock_timesheet_dao", "mock_review_dao", "Manager"]
