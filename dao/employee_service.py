"""EmployeeService - implements IEmployeeService."""

from __future__ import annotations

from typing import Any

from dao.base_service import BaseService
from dao.interfaces import IEmployeeDao, IEmployeeService, IPerformanceReviewDao
from entity import Employee, Manager
from exception import CircularReportingError, EmployeeNotFoundError, ValidationError


class EmployeeService(BaseService, IEmployeeService):
    connection: Any = None

    def __init__(
        self,
        employee_dao: IEmployeeDao | None = None,
        review_dao: IPerformanceReviewDao | None = None,
        connection: Any = None,
    ) -> None:
        super().__init__(connection)
        if employee_dao is None or review_dao is None:
            from dao.sql import EmployeeDao, PerformanceReviewDao
            employee_dao = employee_dao or EmployeeDao(self._db)
            review_dao = review_dao or PerformanceReviewDao(self._db)
        self._employee_dao: IEmployeeDao = employee_dao
        self._review_dao: IPerformanceReviewDao = review_dao

    # ---------------------------------------------------------------- helpers
    def _find_or_raise(self, employee_id: int) -> Employee:
        employee = self._employee_dao.find_by_id(employee_id)
        if employee is None:
            raise EmployeeNotFoundError(employee_id)
        return employee

    def _ensure_no_cycle(self, employee_id: int | None, manager_id: int) -> None:
        """Walk up from the proposed manager; reaching the employee means a cycle."""
        if employee_id is not None and employee_id == manager_id:
            raise CircularReportingError(f"Employee #{employee_id} cannot be their own manager.")
        current = self._find_or_raise(manager_id)
        visited: set[int] = set()
        while current.manager_id is not None and current.employee_id not in visited:
            visited.add(current.employee_id)
            if current.manager_id == employee_id:
                raise CircularReportingError(
                    f"Assigning #{manager_id} as manager of #{employee_id} would create a reporting "
                    f"cycle (#{manager_id} already reports, directly or indirectly, to #{employee_id})."
                )
            parent = self._employee_dao.find_by_id(current.manager_id)
            if parent is None:
                break
            current = parent

    def _ensure_email_unique(self, employee: Employee) -> None:
        existing = self._employee_dao.find_by_email(employee.email)
        if existing is not None and existing.employee_id != employee.employee_id:
            raise ValidationError(f"Email {employee.email} is already used by employee #{existing.employee_id}.")

    # ------------------------------------------------------------------ CRUD
    def get_employee_by_id(self, employee_id: int) -> Employee:
        with self._unit_of_work("load the employee"):
            return self._find_or_raise(employee_id)

    def get_all_employees(self) -> list[Employee]:
        with self._unit_of_work("list employees"):
            return self._employee_dao.find_all()

    def add_employee(self, employee_data: Employee) -> int:
        employee_data.validate()
        with self._unit_of_work("add the employee"):
            self._ensure_email_unique(employee_data)
            if employee_data.manager_id is not None:
                self._find_or_raise(employee_data.manager_id)
            new_id = self._employee_dao.insert(employee_data)
            employee_data.employee_id = new_id
            return new_id

    def update_employee(self, employee_data: Employee) -> Employee:
        employee_data.validate()
        with self._unit_of_work("update the employee"):
            existing = self._find_or_raise(employee_data.employee_id)
            self._ensure_email_unique(employee_data)
            if employee_data.manager_id is not None and employee_data.manager_id != existing.manager_id:
                self._ensure_no_cycle(employee_data.employee_id, employee_data.manager_id)
            self._employee_dao.update(employee_data)
            return employee_data

    def delete_employee(self, employee_id: int) -> bool:
        # One transaction spanning three DAO calls: all succeed or all roll back.
        with self._unit_of_work("delete the employee"):
            self._find_or_raise(employee_id)
            self._employee_dao.clear_manager_for_reports(employee_id)
            self._review_dao.clear_reviewer(employee_id)
            return self._employee_dao.delete(employee_id)

    # ---------------------------------------------------------- domain ops
    def assign_manager(self, employee_id: int, manager_id: int | None) -> Employee:
        with self._unit_of_work("assign the manager"):
            employee = self._find_or_raise(employee_id)
            if manager_id is not None:
                self._ensure_no_cycle(employee_id, manager_id)
            self._employee_dao.update_manager(employee_id, manager_id)
            employee.manager_id = manager_id
            return employee

    def get_direct_reports(self, manager_id: int) -> list[Employee]:
        with self._unit_of_work("load direct reports"):
            self._find_or_raise(manager_id)
            return self._employee_dao.find_direct_reports(manager_id)

    def get_manager(self, manager_id: int) -> Manager:
        with self._unit_of_work("load the manager"):
            employee = self._find_or_raise(manager_id)
            reports = self._employee_dao.find_direct_reports(manager_id)
            return Manager.from_employee(employee, reports)

    def get_reporting_chain(self, employee_id: int) -> list[Employee]:
        with self._unit_of_work("load the reporting chain"):
            chain: list[Employee] = []
            seen = {employee_id}
            current = self._find_or_raise(employee_id)
            while current.manager_id is not None and current.manager_id not in seen:
                seen.add(current.manager_id)
                manager = self._employee_dao.find_by_id(current.manager_id)
                if manager is None:
                    break
                chain.append(manager)
                current = manager
            return chain
