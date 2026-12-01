"""Entity rules, polymorphism, payroll, concurrency, exceptions and PropertyUtil."""

from __future__ import annotations

import dataclasses
import tempfile
import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path

from dao.concurrency_service import ConcurrencyService
from dao.payroll_calculator import PayrollCalculator
from entity import BaseEntity, DateRange, Department, Employee, Manager, Money, PayrollRecord, Plant
from exception import (
    CircularReportingError,
    DataAccessError,
    DuplicateReviewError,
    EmployeeNotFoundError,
    InsufficientLeaveBalanceError,
    InvalidLeaveRequestError,
    InvalidTimesheetError,
    UnauthorizedApprovalError,
    WorkHubError,
)
from tests.support import make_employee, make_review, make_timesheet
from util.property_util import PropertyUtil


class PolymorphismTests(unittest.TestCase):
    def test_loop_over_supertype_uses_overrides_without_type_checks(self) -> None:
        staff: list[Employee] = [make_employee(9), make_employee(4, cls=Manager)]
        self.assertEqual([e.role for e in staff], ["Employee", "Manager"])
        self.assertEqual([e.leave_entitlement("Annual") for e in staff], [20, 25])
        self.assertEqual([e.overtime_multiplier() for e in staff], [Decimal("1.5"), Decimal("0")])

    def test_every_entity_describes_itself(self) -> None:
        entities: list[BaseEntity] = [Plant(1, "P", "C"), Department(1, "D"), make_employee(1)]
        self.assertTrue(all(isinstance(e.describe(), str) and e.describe() for e in entities))

    def test_department_composition_and_headcount(self) -> None:
        department = Department(3, "Production")
        department.add_employee(make_employee(9, department_id=1))
        department.add_employee(make_employee(10, department_id=1))
        self.assertEqual(department.headcount(), 2)
        self.assertTrue(all(e.department_id == 3 for e in department.employees))


class PayrollTests(unittest.TestCase):
    def test_net_pay_equals_gross_minus_deductions(self) -> None:
        record = PayrollRecord(employee=make_employee(9), gross_pay=Decimal("1000"), deductions=Decimal("220.50"))
        self.assertEqual(record.calculate_net_pay(), Money(Decimal("779.50")))
        self.assertEqual(record.net_pay, record.gross_pay - record.deductions)

    def test_calculator_pays_overtime_to_employees_but_not_managers(self) -> None:
        sheets = [make_timesheet(9, date(2026, 10, 1), "10", "2"), make_timesheet(4, date(2026, 10, 1), "10", "2")]
        staff = PayrollCalculator.calculate(make_employee(9, salary="1056000"), sheets, 2026, 10)
        boss = PayrollCalculator.calculate(make_employee(4, salary="1056000", cls=Manager), sheets, 2026, 10)
        # base 88,000/month; hourly 500; 2 h x 500 x 1.5 = 1,500 overtime pay
        self.assertEqual(staff.gross_pay, Money(Decimal("89500")))
        self.assertEqual(boss.gross_pay, Money(Decimal("88000")))
        self.assertEqual(staff.net_pay, staff.gross_pay - staff.deductions)


class ValueObjectTests(unittest.TestCase):
    def test_money_is_immutable(self) -> None:
        money = Money(Decimal("10"))
        with self.assertRaises(dataclasses.FrozenInstanceError):
            money.amount = Decimal("20")  # type: ignore[misc]

    def test_date_range_working_days_and_overlap(self) -> None:
        a = DateRange(date(2026, 11, 20), date(2026, 11, 24))       # Fri..Tue
        self.assertEqual(a.working_days, 3)
        self.assertTrue(a.overlaps(DateRange(date(2026, 11, 24), date(2026, 11, 30))))
        self.assertFalse(a.overlaps(DateRange(date(2026, 11, 25), date(2026, 11, 30))))


class ConcurrencyTests(unittest.TestCase):
    def test_parallel_payroll_aggregates_every_employee_and_records_timestamps(self) -> None:
        employees = [make_employee(i) for i in range(1, 11)]
        sheets = [make_timesheet(i, date(2026, 10, 1), "9", "1") for i in range(1, 11)]
        run = ConcurrencyService(max_workers=5, io_delay=0).run_payroll(employees, sheets, 2026, 10)
        self.assertEqual(len(run.result.records), 10)
        self.assertEqual(run.result.total_net, sum((r.net_pay for r in run.result.records), Money.zero()))
        self.assertLessEqual(run.started, run.finished)
        self.assertEqual(run.workers, 5)

    def test_concurrent_run_is_faster_than_sequential_for_io_bound_tasks(self) -> None:
        service = ConcurrencyService(max_workers=8, io_delay=0.05)
        employees = [make_employee(i) for i in range(1, 9)]
        sequential = service.review_reminder_sweep(employees, [], 2026, sequential=True)
        concurrent = service.review_reminder_sweep(employees, [], 2026)
        self.assertEqual(len(concurrent.result), 8)
        self.assertLess(concurrent.elapsed_seconds, sequential.elapsed_seconds)

    def test_reminder_sweep_skips_reviewed_employees(self) -> None:
        employees = [make_employee(9, manager_id=4), make_employee(10, manager_id=4)]
        run = ConcurrencyService(io_delay=0).review_reminder_sweep(employees, [make_review(1, 9, date(2026, 5, 1))], 2026)
        self.assertEqual([r.employee_id for r in run.result], [10])

    def test_dashboard_tile_failure_does_not_break_other_tiles(self) -> None:
        def broken() -> int:
            raise RuntimeError("timeout")
        run = ConcurrencyService().load_dashboard({"Headcount": lambda: 30, "Broken": broken})
        self.assertEqual(run.result["Headcount"], 30)
        self.assertIn("unavailable", run.result["Broken"])


class ExceptionHierarchyTests(unittest.TestCase):
    def test_all_seven_custom_exceptions_are_workhub_errors(self) -> None:
        for exc_type in (InvalidLeaveRequestError, InsufficientLeaveBalanceError, InvalidTimesheetError,
                         UnauthorizedApprovalError, DuplicateReviewError, EmployeeNotFoundError,
                         CircularReportingError):
            with self.subTest(exc=exc_type.__name__):
                self.assertTrue(issubclass(exc_type, WorkHubError))
                self.assertTrue(exc_type.__name__.endswith("Error"))


class PropertyUtilTests(unittest.TestCase):
    def _write(self, body: str) -> Path:
        handle = tempfile.NamedTemporaryFile("w", suffix=".ini", delete=False, encoding="utf-8")
        handle.write(body)
        handle.close()
        self.addCleanup(Path(handle.name).unlink)
        return Path(handle.name)

    def test_windows_authentication_connection_string(self) -> None:
        path = self._write("[database]\ndriver = ODBC Driver 18 for SQL Server\nhostname = localhost\n"
                           "instance = SQLEXPRESS\nport =\ndatabase = WorkHubDB\ntrusted_connection = yes\n")
        conn = PropertyUtil.get_property_string(path)
        self.assertIn("DRIVER={ODBC Driver 18 for SQL Server}", conn)
        self.assertIn(r"SERVER=localhost\SQLEXPRESS", conn)
        self.assertIn("DATABASE=WorkHubDB", conn)
        self.assertIn("Trusted_Connection=yes", conn)

    def test_sql_authentication_uses_host_port_user_and_password(self) -> None:
        path = self._write("[database]\ndriver = ODBC Driver 18 for SQL Server\nhostname = db.local\nport = 1433\n"
                           "database = WorkHubDB\ntrusted_connection = no\nusername = sa\npassword = p;w}d\n")
        conn = PropertyUtil.get_property_string(path)
        self.assertIn("SERVER=db.local,1433", conn)
        self.assertIn("UID=sa", conn)
        self.assertIn("PWD={p;w}}d}", conn)

    def test_missing_settings_file_raises_data_access_error(self) -> None:
        with self.assertRaises(DataAccessError):
            PropertyUtil.get_property_string("does-not-exist.ini")


if __name__ == "__main__":
    unittest.main()
