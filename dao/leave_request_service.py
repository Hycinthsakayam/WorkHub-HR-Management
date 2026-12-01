"""LeaveRequestService - implements ILeaveRequestService (leave balance and approval workflow)."""

from __future__ import annotations

from datetime import date
from typing import Any

from dao.base_service import BaseService
from dao.interfaces import IEmployeeDao, ILeaveRequestDao, ILeaveRequestService
from entity import APPROVED, PENDING, Employee, LeaveRequest, Manager
from exception import (
    EmployeeNotFoundError,
    InsufficientLeaveBalanceError,
    InvalidLeaveRequestError,
)


class LeaveRequestService(BaseService, ILeaveRequestService):
    """Single, authoritative leave balance and approval workflow per employee.

    Balance for a leave type = yearly entitlement (polymorphic: Manager gets more
    Annual leave) - working days of *approved* leave of that type starting in
    that year.
    """

    connection: Any = None

    def __init__(
        self,
        leave_dao: ILeaveRequestDao | None = None,
        employee_dao: IEmployeeDao | None = None,
        connection: Any = None,
    ) -> None:
        super().__init__(connection)
        if leave_dao is None or employee_dao is None:
            from dao.sql import EmployeeDao, LeaveRequestDao
            leave_dao = leave_dao or LeaveRequestDao(self._db)
            employee_dao = employee_dao or EmployeeDao(self._db)
        self._leave_dao: ILeaveRequestDao = leave_dao
        self._employee_dao: IEmployeeDao = employee_dao

    # ---------------------------------------------------------------- helpers
    def _employee(self, employee_id: int | None) -> Employee:
        employee = self._employee_dao.find_by_id(employee_id) if employee_id is not None else None
        if employee is None:
            raise EmployeeNotFoundError(employee_id)
        return employee

    def _leave(self, leave_id: int) -> LeaveRequest:
        return self._require(self._leave_dao.find_by_id(leave_id), "Leave request", leave_id)

    @staticmethod
    def remaining_balance(employee: Employee, history: list[LeaveRequest], leave_type: str,
                          year: int, exclude_leave_id: int | None = None) -> int | None:
        """Entitlement minus approved working days of this type in ``year`` (None = unlimited)."""
        entitlement = employee.leave_entitlement(leave_type)
        if entitlement is None:
            return None
        used = sum(
            request.calculate_days()
            for request in history
            if request.is_approved
            and request.leave_type == leave_type
            and request.start_date.year == year
            and (exclude_leave_id is None or request.leave_id != exclude_leave_id)
        )
        return entitlement - used

    @staticmethod
    def _ensure_no_overlap(request: LeaveRequest, history: list[LeaveRequest]) -> None:
        for other in history:
            if other.is_approved and other.leave_id != request.leave_id and other.overlaps(request):
                raise InvalidLeaveRequestError(
                    f"Leave {request.period} overlaps already-approved leave #{other.leave_id} ({other.period})."
                )

    def _ensure_balance(self, employee: Employee, request: LeaveRequest,
                        history: list[LeaveRequest]) -> int | None:
        days = request.calculate_days()
        if days == 0:
            raise InvalidLeaveRequestError(f"Leave {request.period} contains no working days.")
        remaining = self.remaining_balance(employee, history, request.leave_type,
                                           request.start_date.year, request.leave_id)
        if remaining is not None and days > remaining:
            raise InsufficientLeaveBalanceError(request.leave_type, days, max(remaining, 0))
        return remaining

    def _approver(self, approver_id: int) -> Manager:
        approver = self._employee(approver_id)
        return Manager.from_employee(approver, self._employee_dao.find_direct_reports(approver_id))

    # ------------------------------------------------------------------ CRUD
    def get_leave_request_by_id(self, leave_request_id: int) -> LeaveRequest:
        with self._unit_of_work("load the leave request"):
            return self._leave(leave_request_id)

    def get_all_leave_requests(self) -> list[LeaveRequest]:
        with self._unit_of_work("list leave requests"):
            return self._leave_dao.find_all()

    def add_leave_request(self, leave_request_data: LeaveRequest) -> int:
        return self.request_leave(leave_request_data)

    def update_leave_request(self, leave_request_data: LeaveRequest) -> LeaveRequest:
        leave_request_data.validate()
        with self._unit_of_work("update the leave request"):
            self._leave(leave_request_data.leave_id)
            employee = self._employee(leave_request_data.employee_id)
            history = self._leave_dao.find_by_employee(employee.employee_id)
            self._ensure_no_overlap(leave_request_data, history)
            if leave_request_data.status in (PENDING, APPROVED):
                self._ensure_balance(employee, leave_request_data, history)
            self._leave_dao.update(leave_request_data)
            return leave_request_data

    def delete_leave_request(self, leave_request_id: int) -> bool:
        with self._unit_of_work("delete the leave request"):
            self._leave(leave_request_id)
            return self._leave_dao.delete(leave_request_id)

    # ---------------------------------------------------------- domain ops
    def request_leave(self, leave_request: LeaveRequest) -> int:
        leave_request.validate()                       # InvalidLeaveRequestError: dates / employee
        with self._unit_of_work("submit the leave request"):
            employee = self._employee(leave_request.employee_id)
            history = self._leave_dao.find_by_employee(employee.employee_id)
            employee.attach_leave_history(history)
            leave_request.status = PENDING
            employee.request_leave(leave_request)      # InvalidLeaveRequestError: overlap
            self._ensure_balance(employee, leave_request, history)   # InsufficientLeaveBalanceError
            new_id = self._leave_dao.insert(leave_request)
            leave_request.leave_id = new_id
            return new_id

    def approve_leave(self, leave_request_id: int, approver_id: int) -> int | None:
        with self._unit_of_work("approve the leave request"):
            request = self._leave(leave_request_id)
            approver = self._approver(approver_id)
            approver.approve_leave(request)            # UnauthorizedApprovalError / not pending
            employee = self._employee(request.employee_id)
            history = self._leave_dao.find_by_employee(employee.employee_id)
            self._ensure_no_overlap(request, history)
            remaining = self._ensure_balance(employee, request, history)
            self._leave_dao.update(request)            # persisted once, only if every rule passed
            return None if remaining is None else remaining - request.calculate_days()

    def reject_leave(self, leave_request_id: int, approver_id: int) -> LeaveRequest:
        with self._unit_of_work("reject the leave request"):
            request = self._leave(leave_request_id)
            self._approver(approver_id).reject_leave(request)
            self._leave_dao.update(request)
            return request

    def get_leave_balance(self, employee_id: int, leave_type: str, year: int | None = None) -> int | None:
        with self._unit_of_work("calculate the leave balance"):
            employee = self._employee(employee_id)
            history = self._leave_dao.find_by_employee(employee_id)
            return self.remaining_balance(employee, history, leave_type.strip().capitalize(),
                                          year or date.today().year)

    def get_leave_requests_for_employee(self, employee_id: int) -> list[LeaveRequest]:
        with self._unit_of_work("load leave requests"):
            self._employee(employee_id)
            return self._leave_dao.find_by_employee(employee_id)
