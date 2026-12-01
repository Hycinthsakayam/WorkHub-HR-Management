"""ReportGenerator - HR reports over collections already loaded from the database.

Every method is pure (no I/O), accepts any iterable and returns an empty
result for empty input.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from entity import Employee, LeaveRequest, Manager, PerformanceReview, Timesheet

_TWO_PLACES = Decimal("0.01")


@dataclass(frozen=True, slots=True)
class SalaryStats:
    """Immutable salary summary for one department."""

    department_id: int | None
    count: int
    minimum: Decimal
    maximum: Decimal
    average: Decimal


class ReportGenerator:

    @staticmethod
    def get_departments_by_headcount(employees: Iterable[Employee]) -> list[tuple[int | None, int]]:
        """(department_id, headcount) pairs, highest headcount first (ties by department id)."""
        counts = Counter(e.department_id for e in employees)
        return sorted(counts.items(), key=lambda item: (-item[1], item[0] is None, item[0] or 0))

    @staticmethod
    def get_employees_on_leave_today(requests: Iterable[LeaveRequest],
                                     today: date | None = None) -> list[LeaveRequest]:
        """Approved leave requests whose date range includes today."""
        today = today or date.today()
        return [r for r in requests if r.is_approved and r.includes(today)]

    @staticmethod
    def get_average_overtime_by_department(timesheets: Iterable[Timesheet],
                                           dept_lookup: Mapping[int, int | None]) -> dict[int | None, Decimal]:
        """Average OvertimeHours per timesheet entry, grouped by the employee's department.

        ``dept_lookup`` maps employee_id -> department_id; timesheets for
        employees not in the lookup are ignored.
        """
        grouped: dict[int | None, list[Decimal]] = defaultdict(list)
        for sheet in timesheets:
            if sheet.employee_id in dept_lookup:
                grouped[dept_lookup[sheet.employee_id]].append(sheet.overtime_hours)
        return {
            dept: (sum(values, Decimal("0")) / len(values)).quantize(_TWO_PLACES, ROUND_HALF_UP)
            for dept, values in sorted(grouped.items(), key=lambda item: (item[0] is None, item[0] or 0))
        }

    @staticmethod
    def get_top_rated_employees(reviews: Iterable[PerformanceReview], top_n: int) -> list[tuple[int, Decimal]]:
        """(employee_id, average rating) for the ``top_n`` best-rated employees."""
        if top_n <= 0:
            return []
        ratings: dict[int, list[int]] = defaultdict(list)
        for review in reviews:
            if review.rating is not None:
                ratings[review.employee_id].append(review.rating)
        averages = [
            (emp_id, (Decimal(sum(values)) / len(values)).quantize(_TWO_PLACES, ROUND_HALF_UP))
            for emp_id, values in ratings.items()
        ]
        averages.sort(key=lambda item: (-item[1], item[0]))
        return averages[:top_n]

    @staticmethod
    def get_pending_leave_approvals(requests: Iterable[LeaveRequest], manager: Manager) -> list[LeaveRequest]:
        """Pending leave requests raised by the manager's direct reports."""
        if manager is None:
            return []
        report_ids = {e.employee_id for e in manager.get_direct_reports()}
        return [r for r in requests if r.is_pending and r.employee_id in report_ids]

    @staticmethod
    def get_salary_distribution_by_department(employees: Iterable[Employee]) -> dict[int | None, SalaryStats]:
        """Min / max / average salary per department."""
        salaries: dict[int | None, list[Decimal]] = defaultdict(list)
        for employee in employees:
            salaries[employee.department_id].append(employee.salary)
        return {
            dept: SalaryStats(
                department_id=dept,
                count=len(values),
                minimum=min(values),
                maximum=max(values),
                average=(sum(values, Decimal("0")) / len(values)).quantize(_TWO_PLACES, ROUND_HALF_UP),
            )
            for dept, values in sorted(salaries.items(), key=lambda item: (item[0] is None, item[0] or 0))
        }
