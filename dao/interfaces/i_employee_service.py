"""IEmployeeService - contract for employee operations."""

from __future__ import annotations

from abc import ABC, abstractmethod

from entity import Employee, Manager


class IEmployeeService(ABC):
    # ------------------------------------------------------------- CRUD (5)
    @abstractmethod
    def get_employee_by_id(self, employee_id: int) -> Employee:
        """Return the employee or raise EmployeeNotFoundError."""

    @abstractmethod
    def get_all_employees(self) -> list[Employee]: ...

    @abstractmethod
    def add_employee(self, employee_data: Employee) -> int:
        """Validate and persist a new employee; return the new EmployeeID."""

    @abstractmethod
    def update_employee(self, employee_data: Employee) -> Employee: ...

    @abstractmethod
    def delete_employee(self, employee_id: int) -> bool: ...

    # --------------------------------------------------- domain operations
    @abstractmethod
    def assign_manager(self, employee_id: int, manager_id: int | None) -> Employee:
        """Change an employee's manager; CircularReportingError if it creates a cycle."""

    @abstractmethod
    def get_direct_reports(self, manager_id: int) -> list[Employee]: ...

    @abstractmethod
    def get_manager(self, manager_id: int) -> Manager:
        """Load an employee as a Manager object with direct reports attached."""

    @abstractmethod
    def get_reporting_chain(self, employee_id: int) -> list[Employee]:
        """The employee's managers, from direct manager up to the top of the hierarchy."""
