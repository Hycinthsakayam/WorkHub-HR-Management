"""IDepartmentService - contract for department operations."""

from __future__ import annotations

from abc import ABC, abstractmethod

from entity import Department


class IDepartmentService(ABC):
    # ------------------------------------------------------------- CRUD (5)
    @abstractmethod
    def get_department_by_id(self, department_id: int) -> Department: ...

    @abstractmethod
    def get_all_departments(self) -> list[Department]: ...

    @abstractmethod
    def add_department(self, department_data: Department) -> int: ...

    @abstractmethod
    def update_department(self, department_data: Department) -> Department: ...

    @abstractmethod
    def delete_department(self, department_id: int) -> bool: ...

    # --------------------------------------------------- domain operations
    @abstractmethod
    def get_headcount(self, department_id: int) -> int: ...

    @abstractmethod
    def get_department_with_employees(self, department_id: int) -> Department:
        """The department with its Employee objects attached (composition)."""
