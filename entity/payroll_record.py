"""PayrollRecord entity (computed from salary + timesheets; not a database table)."""

from __future__ import annotations

from decimal import Decimal

from entity.base_entity import BaseEntity
from entity.employee import Employee
from entity.value_objects import Money
from exception import ValidationError


def _money(value: Money | Decimal | int | float | str, currency: str) -> Money:
    return value if isinstance(value, Money) else Money(Decimal(str(value)), currency)


class PayrollRecord(BaseEntity):
    """Monthly payroll for one employee.

    Business rule: net pay always equals gross pay minus deductions. NetPay is a
    read-only, derived property, so the invariant cannot be broken.
    """

    def __init__(
        self,
        payroll_id: int | None = None,
        employee: Employee | None = None,
        gross_pay: Money | Decimal | int | float | str = Decimal("0"),
        deductions: Money | Decimal | int | float | str = Decimal("0"),
        period: str = "",
        overtime_hours: Decimal = Decimal("0"),
        currency: str = "INR",
    ) -> None:
        self._payroll_id = payroll_id
        self._employee = employee
        self._currency = currency
        self._period = period
        self._overtime_hours = Decimal(str(overtime_hours))
        self._gross_pay = Money.zero(currency)
        self._deductions = Money.zero(currency)
        self.gross_pay = gross_pay
        self.deductions = deductions

    @property
    def entity_id(self) -> int | None:
        return self._payroll_id

    @property
    def payroll_id(self) -> int | None:
        return self._payroll_id

    @payroll_id.setter
    def payroll_id(self, value: int | None) -> None:
        self._payroll_id = value

    @property
    def employee(self) -> Employee | None:
        return self._employee

    @employee.setter
    def employee(self, value: Employee | None) -> None:
        self._employee = value

    @property
    def employee_id(self) -> int | None:
        return self._employee.employee_id if self._employee is not None else None

    @property
    def period(self) -> str:
        return self._period

    @property
    def overtime_hours(self) -> Decimal:
        return self._overtime_hours

    @property
    def gross_pay(self) -> Money:
        return self._gross_pay

    @gross_pay.setter
    def gross_pay(self, value: Money | Decimal | int | float | str) -> None:
        money = _money(value, self._currency)
        if money.is_negative():
            raise ValidationError("Gross pay cannot be negative.")
        self._gross_pay = money

    @property
    def deductions(self) -> Money:
        return self._deductions

    @deductions.setter
    def deductions(self, value: Money | Decimal | int | float | str) -> None:
        money = _money(value, self._currency)
        if money.is_negative():
            raise ValidationError("Deductions cannot be negative.")
        self._deductions = money

    @property
    def net_pay(self) -> Money:
        return self.calculate_net_pay()

    def calculate_net_pay(self) -> Money:
        """NetPay = GrossPay - Deductions."""
        return self._gross_pay - self._deductions

    def validate(self) -> None:
        if self._deductions.amount > self._gross_pay.amount:
            raise ValidationError("Deductions cannot exceed gross pay.")

    def describe(self) -> str:
        name = self._employee.full_name if self._employee else "?"
        return (f"[Payroll] {self._period} #{self.employee_id} {name}: gross {self._gross_pay}, "
                f"deductions {self._deductions}, net {self.net_pay}")

    def __repr__(self) -> str:
        return f"PayrollRecord(employee_id={self.employee_id!r}, period={self._period!r}, net={self.net_pay})"
