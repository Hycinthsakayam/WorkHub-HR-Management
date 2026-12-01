"""TC09 - ReportGenerator with normal data and empty input."""

from __future__ import annotations

import unittest
from datetime import date
from decimal import Decimal

from dao.report_generator import ReportGenerator
from entity import APPROVED, PENDING, REJECTED, Manager
from tests.support import make_employee, make_leave, make_review, make_timesheet

TODAY = date(2026, 11, 19)


class TC09ReportTests(unittest.TestCase):
    def setUp(self) -> None:
        self.reports = ReportGenerator()
        self.requests = [
            make_leave(1, 12, date(2026, 11, 16), date(2026, 11, 20), APPROVED),   # on leave today
            make_leave(2, 18, date(2026, 11, 19), date(2026, 11, 19), APPROVED),   # single day = today
            make_leave(3, 9, date(2026, 11, 19), date(2026, 11, 20), PENDING),     # not approved
            make_leave(4, 10, date(2026, 11, 1), date(2026, 11, 18), APPROVED),    # ended yesterday
            make_leave(5, 11, date(2026, 11, 19), date(2026, 11, 21), REJECTED),
            make_leave(6, 30, date(2026, 12, 1), date(2026, 12, 2), PENDING),      # not Sneha's report
        ]

    # ---------------------------------------------- GetEmployeesOnLeaveToday
    def test_employees_on_leave_today_returns_only_approved_covering_today(self) -> None:
        result = self.reports.get_employees_on_leave_today(self.requests, TODAY)
        self.assertEqual([r.leave_id for r in result], [1, 2])

    def test_employees_on_leave_today_empty_input(self) -> None:
        self.assertEqual(self.reports.get_employees_on_leave_today([], TODAY), [])

    # ---------------------------------------------- GetPendingLeaveApprovals
    def test_pending_leave_approvals_for_manager_direct_reports_only(self) -> None:
        manager = Manager(4, "Sneha", "Iyer", "sneha@ferrovia.com")
        for emp_id in (9, 10, 11):
            manager.add_direct_report(make_employee(emp_id))
        result = self.reports.get_pending_leave_approvals(self.requests, manager)
        self.assertEqual([r.leave_id for r in result], [3])

    def test_pending_leave_approvals_empty_input(self) -> None:
        manager = Manager(4, "Sneha", "Iyer", "sneha@ferrovia.com")
        self.assertEqual(self.reports.get_pending_leave_approvals([], manager), [])
        self.assertEqual(self.reports.get_pending_leave_approvals(self.requests, manager), [])

    # ----------------------------------------- GetAverageOvertimeByDepartment
    def test_average_overtime_by_department(self) -> None:
        sheets = [
            make_timesheet(9, TODAY, "10", "2"),
            make_timesheet(9, TODAY, "9", "1"),
            make_timesheet(12, TODAY, "8", "0"),
            make_timesheet(99, TODAY, "12", "4"),       # unknown employee -> ignored
        ]
        result = self.reports.get_average_overtime_by_department(sheets, {9: 3, 12: 5})
        self.assertEqual(result, {3: Decimal("1.50"), 5: Decimal("0.00")})

    def test_average_overtime_empty_input(self) -> None:
        self.assertEqual(self.reports.get_average_overtime_by_department([], {9: 3}), {})
        self.assertEqual(self.reports.get_average_overtime_by_department([make_timesheet(9, TODAY, "8")], {}), {})

    # -------------------------------------------- the remaining three reports
    def test_departments_by_headcount_sorted_descending(self) -> None:
        employees = [make_employee(i, department_id=d) for i, d in [(1, 2), (2, 1), (3, 2), (4, 3), (5, 2), (6, 1)]]
        self.assertEqual(self.reports.get_departments_by_headcount(employees), [(2, 3), (1, 2), (3, 1)])
        self.assertEqual(self.reports.get_departments_by_headcount([]), [])

    def test_top_rated_employees(self) -> None:
        reviews = [make_review(1, 9, TODAY, 3), make_review(2, 9, TODAY, 5), make_review(3, 10, TODAY, 5),
                   make_review(4, 11, TODAY, 2)]
        self.assertEqual(self.reports.get_top_rated_employees(reviews, 2), [(10, Decimal("5.00")), (9, Decimal("4.00"))])
        self.assertEqual(self.reports.get_top_rated_employees(reviews, 0), [])
        self.assertEqual(self.reports.get_top_rated_employees([], 3), [])

    def test_salary_distribution_by_department(self) -> None:
        employees = [make_employee(1, department_id=1, salary="100"), make_employee(2, department_id=1, salary="300"),
                     make_employee(3, department_id=2, salary="50")]
        stats = self.reports.get_salary_distribution_by_department(employees)
        self.assertEqual((stats[1].minimum, stats[1].maximum, stats[1].average, stats[1].count),
                         (Decimal("100"), Decimal("300"), Decimal("200.00"), 2))
        self.assertEqual(stats[2].count, 1)
        self.assertEqual(self.reports.get_salary_distribution_by_department([]), {})


if __name__ == "__main__":
    unittest.main()
