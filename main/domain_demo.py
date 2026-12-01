"""Sprint 2 console demo of the domain model - runs entirely in memory, no database.

Run with:  python -m main.domain_demo
"""

from __future__ import annotations

import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from entity import (  # noqa: E402
    BaseEntity,
    DateRange,
    Department,
    Employee,
    LeaveRequest,
    Manager,
    Money,
    PayrollRecord,
    PerformanceReview,
    Plant,
    Timesheet,
)
from exception import WorkHubError  # noqa: E402


def _expect_rule_violation(label: str, action) -> None:  # noqa: ANN001
    try:
        action()
        print(f"   [!] {label}: no error raised")
    except WorkHubError as exc:
        print(f"   [rule] {label} -> {type(exc).__name__}: {exc}")


def run_domain_demo() -> None:
    print("\n=== Domain model demo (in memory, no database) ===")

    plant = Plant(1, "Ferrovia Pune Works", "Pune")
    production = Department(3, "Production - Pune", plant=plant)
    head = Manager(4, "Sneha", "Iyer", "sneha.iyer@ferrovia.com", 3, salary=Decimal("1650000"))
    rohan = Employee(9, "Rohan", "Kulkarni", "rohan.kulkarni@ferrovia.com", salary=Decimal("620000"))
    aditya = Employee(11, "Aditya", "Joshi", "aditya.joshi@ferrovia.com", salary=Decimal("540000"))

    # Composition: Department has a Plant and Employees; Manager has direct reports.
    for person in (head, rohan, aditya):
        production.add_employee(person)
    head.add_direct_report(rohan)
    head.add_direct_report(aditya)
    print(f"\n1) Composition\n   {production.describe()}\n   Plant: {production.plant.describe()}")

    # Runtime polymorphism: same calls, different behaviour, no type checks.
    print("\n2) Polymorphism over list[Employee] (no isinstance checks)")
    for person in [rohan, head, aditya]:
        print(f"   {person.full_name:<15} role={person.role:<8} annual leave={person.leave_entitlement('Annual')} "
              f"overtime x{person.overtime_multiplier()} direct reports={len(person.get_direct_reports())}")

    print("\n3) Polymorphism over list[BaseEntity] -> describe()")
    leave = LeaveRequest(1, rohan, "Annual", date(2026, 12, 21), date(2026, 12, 24))
    sheet = Timesheet(1, rohan, date(2026, 10, 5), Decimal("9.5"), Decimal("1.5"))
    review = PerformanceReview(1, rohan, head, 4, "Reliable line supervisor.", date(2026, 10, 15))
    payroll = PayrollRecord(1, rohan, Decimal("61574.34"), Decimal("12357.43"), "2026-10")
    entities: list[BaseEntity] = [plant, production, head, rohan, leave, sheet, review, payroll]
    for item in entities:
        print(f"   {item.describe()}")

    print("\n4) Domain methods")
    rohan.request_leave(leave)
    print(f"   Rohan requested leave: {leave.calculate_days()} working day(s) for {leave.period}")
    head.approve_leave(leave)
    print(f"   Sneha approved it -> status {leave.status}")
    sheet.validate_hours()
    print(f"   Timesheet hours valid: {sheet.hours_worked} h")
    print(f"   Payroll net pay = {payroll.gross_pay} - {payroll.deductions} = {payroll.calculate_net_pay()}")
    done = head.conduct_review(aditya, 5, "Excellent quarter.", date(2026, 11, 1))
    print(f"   Sneha reviewed Aditya: rating {done.rating}, submitted={done.is_submitted}")

    print("\n5) Immutable value objects")
    salary = Money(Decimal("51666.67"))
    print(f"   {salary} + {Money(5000)} = {salary + Money(5000)} (original unchanged: {salary})")
    print(f"   DateRange {DateRange(date(2026, 11, 20), date(2026, 11, 24))} has "
          f"{DateRange(date(2026, 11, 20), date(2026, 11, 24)).working_days} working days")

    print("\n6) Business-rule violations")
    _expect_rule_violation("Employee as own manager", lambda: setattr(rohan, "manager", rohan))
    _expect_rule_violation("Reporting cycle", lambda: head.__setattr__("manager", rohan))
    _expect_rule_violation("Negative salary", lambda: setattr(aditya, "salary", -1))
    _expect_rule_violation("End date before start date",
                           lambda: LeaveRequest(employee=rohan, start_date=date(2026, 5, 10), end_date=date(2026, 5, 1)))
    _expect_rule_violation("Leave overlapping approved leave",
                           lambda: rohan.request_leave(LeaveRequest(employee=rohan, start_date=date(2026, 12, 23),
                                                                    end_date=date(2026, 12, 29))))
    _expect_rule_violation("25 hours in a day", lambda: Timesheet(employee=rohan, hours_worked=25))
    _expect_rule_violation("Rating of 6", lambda: PerformanceReview(employee=rohan, rating=6))
    outsider = Manager(6, "Ananya", "Desai", "ananya.desai@ferrovia.com")
    pending = LeaveRequest(2, aditya, "Casual", date(2026, 12, 1), date(2026, 12, 1))
    _expect_rule_violation("Approval by someone else's manager", lambda: outsider.approve_leave(pending))
    _expect_rule_violation("Approving an already-approved leave", lambda: head.approve_leave(leave))
    _expect_rule_violation("Money currency mismatch", lambda: Money(1, "INR") + Money(1, "USD"))
    print()


if __name__ == "__main__":
    run_domain_demo()
