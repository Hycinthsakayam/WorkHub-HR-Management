"""Department entity."""

from __future__ import annotations

from entity.base_entity import BaseEntity
from entity.employee import Employee
from entity.plant import Plant
from exception import ValidationError


class Department(BaseEntity):
    """A department; *has* a Plant and *has* many Employees (composition)."""

    def __init__(
        self,
        department_id: int | None = None,
        department_name: str = "",
        plant_id: int | None = None,
        employees: list[Employee] | None = None,
        plant: Plant | None = None,
    ) -> None:
        self._department_id = department_id
        self._department_name = department_name
        self._plant: Plant | None = plant
        self._plant_id = plant.plant_id if plant is not None else plant_id
        self._employees: list[Employee] = []
        for employee in employees or []:
            self.add_employee(employee)

    @property
    def entity_id(self) -> int | None:
        return self._department_id

    @property
    def department_id(self) -> int | None:
        return self._department_id

    @department_id.setter
    def department_id(self, value: int | None) -> None:
        self._department_id = value
        for employee in self._employees:
            employee.department_id = value

    @property
    def department_name(self) -> str:
        return self._department_name

    @department_name.setter
    def department_name(self, value: str) -> None:
        if not value or not value.strip():
            raise ValidationError("Department name is required.")
        if len(value.strip()) > 100:
            raise ValidationError("Department name must be at most 100 characters.")
        self._department_name = value.strip()

    @property
    def plant_id(self) -> int | None:
        return self._plant.plant_id if self._plant is not None else self._plant_id

    @plant_id.setter
    def plant_id(self, value: int | None) -> None:
        if self._plant is not None and self._plant.plant_id != value:
            self._plant = None
        self._plant_id = value

    @property
    def plant(self) -> Plant | None:
        return self._plant

    @plant.setter
    def plant(self, value: Plant | None) -> None:
        self._plant = value
        self._plant_id = value.plant_id if value is not None else None

    @property
    def employees(self) -> list[Employee]:
        return list(self._employees)

    def add_employee(self, employee: Employee) -> None:
        """Add an employee to the department (sets the employee's DepartmentID)."""
        if employee in self._employees:
            return
        employee.department_id = self._department_id
        self._employees.append(employee)

    def remove_employee(self, employee: Employee) -> None:
        if employee in self._employees:
            self._employees.remove(employee)

    def headcount(self) -> int:
        return len(self._employees)

    def validate(self) -> None:
        self.department_name = self._department_name

    def describe(self) -> str:
        return (f"[Department] #{self._department_id} {self._department_name} "
                f"(plant {self.plant_id}, headcount {self.headcount()})")

    def __repr__(self) -> str:
        return f"Department(department_id={self._department_id!r}, name={self._department_name!r})"
