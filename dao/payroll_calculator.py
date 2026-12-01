"""PayrollCalculator - aggregates timesheets into a PayrollRecord (pure domain logic, no I/O)."""

from __future__ import annotations

from collections.abc import Iterable
from decimal import Decimal

from entity import Employee, Money, PayrollRecord, Timesheet

STANDARD_HOURS_PER_MONTH = Decimal("176")   # 22 working days x 8 h
PROVIDENT_FUND_RATE = Decimal("0.12")       # on base pay
INCOME_TAX_RATE = Decimal("0.10")           # flat rate on gross pay (simplified)


class PayrollCalculator:
    """Monthly payroll: base = salary / 12; overtime paid at hourly rate x overtime multiplier.

    ``employee.overtime_multiplier()`` is polymorphic - a Manager returns 0, so
    managers receive no overtime pay without any type checks here.
    """

    @staticmethod
    def calculate(employee: Employee, timesheets: Iterable[Timesheet], year: int, month: int,
                  currency: str = "INR") -> PayrollRecord:
        overtime_hours = sum(
            (t.overtime_hours for t in timesheets
             if t.employee_id == employee.employee_id
             and t.work_date.year == year and t.work_date.month == month),
            Decimal("0"),
        )
        base = employee.monthly_base_pay(currency)
        hourly_rate = base.amount / STANDARD_HOURS_PER_MONTH
        overtime_pay = Money(hourly_rate * overtime_hours * employee.overtime_multiplier(), currency)
        gross = base + overtime_pay
        deductions = base * PROVIDENT_FUND_RATE + gross * INCOME_TAX_RATE
        record = PayrollRecord(employee=employee, gross_pay=gross, deductions=deductions,
                               period=f"{year}-{month:02d}", overtime_hours=overtime_hours,
                               currency=currency)
        record.validate()
        return record
