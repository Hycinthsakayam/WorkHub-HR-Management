"""DepartmentService - implements IDepartmentService."""

from __future__ import annotations

from typing import Any

from dao.base_service import BaseService
from dao.interfaces import IDepartmentDao, IDepartmentService, IEmployeeDao, IPlantDao
from entity import Department
from exception import ValidationError


class DepartmentService(BaseService, IDepartmentService):
    connection: Any = None

    def __init__(
        self,
        department_dao: IDepartmentDao | None = None,
        employee_dao: IEmployeeDao | None = None,
        plant_dao: IPlantDao | None = None,
        connection: Any = None,
    ) -> None:
        super().__init__(connection)
        if department_dao is None or employee_dao is None or plant_dao is None:
            from dao.sql import DepartmentDao, EmployeeDao, PlantDao
            department_dao = department_dao or DepartmentDao(self._db)
            employee_dao = employee_dao or EmployeeDao(self._db)
            plant_dao = plant_dao or PlantDao(self._db)
        self._department_dao: IDepartmentDao = department_dao
        self._employee_dao: IEmployeeDao = employee_dao
        self._plant_dao: IPlantDao = plant_dao

    def _find_or_raise(self, department_id: int) -> Department:
        return self._require(self._department_dao.find_by_id(department_id), "Department", department_id)

    def _ensure_plant_exists(self, department: Department) -> None:
        if department.plant_id is not None:
            self._require(self._plant_dao.find_by_id(department.plant_id), "Plant", department.plant_id)

    def get_department_by_id(self, department_id: int) -> Department:
        with self._unit_of_work("load the department"):
            return self._find_or_raise(department_id)

    def get_all_departments(self) -> list[Department]:
        with self._unit_of_work("list departments"):
            return self._department_dao.find_all()

    def add_department(self, department_data: Department) -> int:
        department_data.validate()
        with self._unit_of_work("add the department"):
            self._ensure_plant_exists(department_data)
            new_id = self._department_dao.insert(department_data)
            department_data.department_id = new_id
            return new_id

    def update_department(self, department_data: Department) -> Department:
        department_data.validate()
        with self._unit_of_work("update the department"):
            self._find_or_raise(department_data.department_id)
            self._ensure_plant_exists(department_data)
            self._department_dao.update(department_data)
            return department_data

    def delete_department(self, department_id: int) -> bool:
        with self._unit_of_work("delete the department"):
            self._find_or_raise(department_id)
            headcount = self._department_dao.count_employees(department_id)
            if headcount:
                raise ValidationError(
                    f"Department #{department_id} still has {headcount} employee(s); reassign them first.")
            return self._department_dao.delete(department_id)

    def get_headcount(self, department_id: int) -> int:
        with self._unit_of_work("count department employees"):
            self._find_or_raise(department_id)
            return self._department_dao.count_employees(department_id)

    def get_department_with_employees(self, department_id: int) -> Department:
        with self._unit_of_work("load the department"):
            department = self._find_or_raise(department_id)
            if department.plant_id is not None:
                department.plant = self._plant_dao.find_by_id(department.plant_id)
            for employee in self._employee_dao.find_by_department(department_id):
                department.add_employee(employee)
            return department
