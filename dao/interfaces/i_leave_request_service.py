"""ILeaveRequestService - contract for leave management."""

from __future__ import annotations

from abc import ABC, abstractmethod

from entity import LeaveRequest


class ILeaveRequestService(ABC):
    # ------------------------------------------------------------- CRUD (5)
    @abstractmethod
    def get_leave_request_by_id(self, leave_request_id: int) -> LeaveRequest: ...

    @abstractmethod
    def get_all_leave_requests(self) -> list[LeaveRequest]: ...

    @abstractmethod
    def add_leave_request(self, leave_request_data: LeaveRequest) -> int: ...

    @abstractmethod
    def update_leave_request(self, leave_request_data: LeaveRequest) -> LeaveRequest: ...

    @abstractmethod
    def delete_leave_request(self, leave_request_id: int) -> bool: ...

    # --------------------------------------------------- domain operations
    @abstractmethod
    def request_leave(self, leave_request: LeaveRequest) -> int:
        """Validate dates, overlaps and balance, then persist as Pending.

        Raises InvalidLeaveRequestError or InsufficientLeaveBalanceError.
        """

    @abstractmethod
    def approve_leave(self, leave_request_id: int, approver_id: int) -> int | None:
        """Approve as the requester's manager and return the remaining balance.

        Raises UnauthorizedApprovalError if the approver is not the manager.
        """

    @abstractmethod
    def reject_leave(self, leave_request_id: int, approver_id: int) -> LeaveRequest: ...

    @abstractmethod
    def get_leave_balance(self, employee_id: int, leave_type: str, year: int | None = None) -> int | None:
        """Remaining working days for the leave type in the year (None = unlimited)."""

    @abstractmethod
    def get_leave_requests_for_employee(self, employee_id: int) -> list[LeaveRequest]: ...
