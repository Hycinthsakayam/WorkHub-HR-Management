"""Manager entity - inherits from Employee."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

from entity.employee import Employee
from exception import UnauthorizedApprovalError

if TYPE_CHECKING:  # pragma: no cover
    from entity.leave_request import LeaveRequest
    from entity.performance_review import PerformanceReview


class Manager(Employee):
    """An employee with direct reports who can approve leave and conduct reviews.

    Overrides (runtime polymorphism):
      * ``role``                 -> "Manager"
      * ``leave_entitlement()``  -> 5 extra Annual days
      * ``overtime_multiplier()``-> 0 (managers are overtime-exempt)
      * ``get_direct_reports()`` -> the real list of reports
    """

    ROLE = "Manager"
    EXTRA_ANNUAL_DAYS = 5

    def __init__(
        self,
        employee_id: int | None = None,
        first_name: str = "",
        last_name: str = "",
        email: str = "",
        department_id: int | None = None,
        manager: Employee | None = None,
        hire_date: date | None = None,
        salary: Decimal | int | float | str = Decimal("0"),
        manager_id: int | None = None,
        direct_reports: list[Employee] | None = None,
    ) -> None:
        super().__init__(employee_id, first_name, last_name, email, department_id,
                         manager, hire_date, salary, manager_id)
        self._direct_reports: list[Employee] = []
        for report in direct_reports or []:
            self.add_direct_report(report)

    @classmethod
    def from_employee(cls, employee: Employee, direct_reports: list[Employee] | None = None) -> "Manager":
        """Promote / view an existing Employee as a Manager."""
        manager = cls(employee.employee_id, employee.first_name, employee.last_name, employee.email,
                      employee.department_id, None, employee.hire_date, employee.salary,
                      employee.manager_id)
        for report in direct_reports or []:
            manager.add_direct_report(report)
        return manager

    # ------------------------------------------------------------ properties
    @property
    def direct_reports(self) -> list[Employee]:
        return list(self._direct_reports)

    def direct_report_ids(self) -> set[int]:
        return {r.employee_id for r in self._direct_reports if r.employee_id is not None}

    def add_direct_report(self, employee: Employee) -> None:
        employee.manager = self       # Employee setter raises CircularReportingError on cycles
        if employee not in self._direct_reports:
            self._direct_reports.append(employee)

    def remove_direct_report(self, employee: Employee) -> None:
        if employee in self._direct_reports:
            self._direct_reports.remove(employee)
            employee.manager = None

    # -------------------------------------------------------------- overrides
    def get_direct_reports(self) -> list[Employee]:
        return self.direct_reports

    def leave_entitlement(self, leave_type: str) -> int | None:
        base = super().leave_entitlement(leave_type)
        return base + self.EXTRA_ANNUAL_DAYS if leave_type == "Annual" and base is not None else base

    def overtime_multiplier(self) -> Decimal:
        return Decimal("0")

    def describe(self) -> str:
        if not self._direct_reports:          # reports not loaded (e.g. a plain DAO lookup)
            return super().describe()
        return f"{super().describe()}, {len(self._direct_reports)} direct report(s)"

    # ---------------------------------------------------------- domain logic
    def _ensure_reports_to_me(self, employee_id: int | None, action: str) -> None:
        if employee_id not in self.direct_report_ids():
            raise UnauthorizedApprovalError(
                f"{self.full_name or 'Manager #' + str(self.employee_id)} is not the manager of "
                f"employee #{employee_id} and cannot {action}."
            )

    def approve_leave(self, leave_request: "LeaveRequest") -> "LeaveRequest":
        """Approve a direct report's leave; UnauthorizedApprovalError otherwise."""
        self._ensure_reports_to_me(leave_request.employee_id, "approve this leave request")
        leave_request.approve()
        return leave_request

    def reject_leave(self, leave_request: "LeaveRequest") -> "LeaveRequest":
        self._ensure_reports_to_me(leave_request.employee_id, "reject this leave request")
        leave_request.reject()
        return leave_request

    def conduct_review(
        self,
        employee: Employee,
        rating: int,
        comments: str = "",
        review_date: date | None = None,
    ) -> "PerformanceReview":
        """Create and submit a performance review for one of this manager's reports."""
        from entity.performance_review import PerformanceReview  # local import avoids a cycle

        self._ensure_reports_to_me(employee.employee_id, "review this employee")
        review = PerformanceReview(employee=employee, reviewer=self, rating=rating,
                                   comments=comments, review_date=review_date)
        return review.submit()
