"""DAO contracts (abstract base classes).

Services talk to the data layer only through these interfaces, never through a
concrete class - so unit tests can replace them with ``unittest.mock`` objects.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date
from typing import Generic, TypeVar

from entity import Department, Employee, LeaveRequest, PerformanceReview, Plant, Timesheet

T = TypeVar("T")


class ICrudDao(ABC, Generic[T]):
    """Basic CRUD operations shared by every table."""

    @abstractmethod
    def find_by_id(self, entity_id: int) -> T | None: ...

    @abstractmethod
    def find_all(self) -> list[T]: ...

    @abstractmethod
    def insert(self, entity: T) -> int:
        """Insert the row and return the generated primary key."""

    @abstractmethod
    def update(self, entity: T) -> bool:
        """Update the row; return False if no row matched."""

    @abstractmethod
    def delete(self, entity_id: int) -> bool:
        """Delete the row; return False if no row matched."""


class IPlantDao(ICrudDao[Plant]):
    @abstractmethod
    def count_departments(self, plant_id: int) -> int: ...


class IDepartmentDao(ICrudDao[Department]):
    @abstractmethod
    def count_employees(self, department_id: int) -> int: ...


class IEmployeeDao(ICrudDao[Employee]):
    @abstractmethod
    def find_by_email(self, email: str) -> Employee | None: ...

    @abstractmethod
    def find_direct_reports(self, manager_id: int) -> list[Employee]: ...

    @abstractmethod
    def find_by_department(self, department_id: int) -> list[Employee]: ...

    @abstractmethod
    def update_manager(self, employee_id: int, manager_id: int | None) -> bool: ...

    @abstractmethod
    def clear_manager_for_reports(self, manager_id: int) -> int:
        """Set ManagerID = NULL for everyone who reports to ``manager_id``."""


class ILeaveRequestDao(ICrudDao[LeaveRequest]):
    @abstractmethod
    def find_by_employee(self, employee_id: int) -> list[LeaveRequest]: ...

    @abstractmethod
    def find_by_status(self, status: str) -> list[LeaveRequest]: ...


class ITimesheetDao(ICrudDao[Timesheet]):
    @abstractmethod
    def find_by_employee(self, employee_id: int, start: date | None = None,
                         end: date | None = None) -> list[Timesheet]: ...

    @abstractmethod
    def find_by_employee_and_date(self, employee_id: int, work_date: date) -> list[Timesheet]: ...

    @abstractmethod
    def find_by_period(self, start: date, end: date) -> list[Timesheet]: ...


class IPerformanceReviewDao(ICrudDao[PerformanceReview]):
    @abstractmethod
    def find_by_employee(self, employee_id: int) -> list[PerformanceReview]: ...

    @abstractmethod
    def find_by_cycle(self, year: int) -> list[PerformanceReview]: ...

    @abstractmethod
    def clear_reviewer(self, reviewer_id: int) -> int:
        """Set ReviewerID = NULL on reviews written by ``reviewer_id``."""
