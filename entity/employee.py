"""Employee entity."""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import TYPE_CHECKING

from entity.base_entity import BaseEntity
from entity.value_objects import Money
from exception import CircularReportingError, InvalidLeaveRequestError, ValidationError

if TYPE_CHECKING:  # pragma: no cover - imports for type hints only
    from entity.leave_request import LeaveRequest

#: Yearly leave entitlement (working days) per leave type. ``None`` = unlimited.
LEAVE_ENTITLEMENTS: dict[str, int | None] = {"Annual": 20, "Sick": 10, "Casual": 6, "Unpaid": None}
LEAVE_TYPES: tuple[str, ...] = tuple(LEAVE_ENTITLEMENTS)

_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def to_decimal(value: object, field_name: str) -> Decimal:
    """Convert user / database input into a Decimal or raise ValidationError."""
    try:
        return value if isinstance(value, Decimal) else Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValidationError(f"{field_name} must be a number, got {value!r}.") from exc


class Employee(BaseEntity):
    """An employee of Ferrovia Industrial Group.

    Business rules enforced here:
      * an employee cannot be their own manager (directly or through a chain);
      * salary must be non-negative.
    """

    ROLE = "Employee"
    OVERTIME_MULTIPLIER = Decimal("1.5")   # overtime is paid at 1.5x the hourly rate

    def __init__(
        self,
        employee_id: int | None = None,
        first_name: str = "",
        last_name: str = "",
        email: str = "",
        department_id: int | None = None,
        manager: "Employee | None" = None,
        hire_date: date | None = None,
        salary: Decimal | int | float | str = Decimal("0"),
        manager_id: int | None = None,
    ) -> None:
        self._employee_id = employee_id
        self._first_name = first_name
        self._last_name = last_name
        self._email = email
        self._department_id = department_id
        self._hire_date = hire_date or date.today()
        self._salary = Decimal("0")
        self._manager: Employee | None = None
        self._manager_id: int | None = None
        self._leave_requests: list[LeaveRequest] = []
        self.salary = salary                      # validated setter
        if manager is not None:
            self.manager = manager                # validated setter
        elif manager_id is not None:
            self.manager_id = manager_id          # validated setter

    # ------------------------------------------------------------------ props
    @property
    def entity_id(self) -> int | None:
        return self._employee_id

    @property
    def employee_id(self) -> int | None:
        return self._employee_id

    @employee_id.setter
    def employee_id(self, value: int | None) -> None:
        if value is not None and value == self._manager_id:
            raise CircularReportingError("An employee cannot be their own manager.")
        self._employee_id = value

    @property
    def first_name(self) -> str:
        return self._first_name

    @first_name.setter
    def first_name(self, value: str) -> None:
        if not value or not value.strip():
            raise ValidationError("First name is required.")
        if len(value.strip()) > 50:
            raise ValidationError("First name must be at most 50 characters.")
        self._first_name = value.strip()

    @property
    def last_name(self) -> str:
        return self._last_name

    @last_name.setter
    def last_name(self, value: str) -> None:
        if not value or not value.strip():
            raise ValidationError("Last name is required.")
        if len(value.strip()) > 50:
            raise ValidationError("Last name must be at most 50 characters.")
        self._last_name = value.strip()

    @property
    def full_name(self) -> str:
        return f"{self._first_name} {self._last_name}".strip()

    @property
    def email(self) -> str:
        return self._email

    @email.setter
    def email(self, value: str) -> None:
        value = (value or "").strip()
        if not _EMAIL_PATTERN.match(value) or len(value) > 100:
            raise ValidationError(f"Invalid email address: {value!r}.")
        self._email = value

    @property
    def department_id(self) -> int | None:
        return self._department_id

    @department_id.setter
    def department_id(self, value: int | None) -> None:
        self._department_id = value

    @property
    def hire_date(self) -> date:
        return self._hire_date

    @hire_date.setter
    def hire_date(self, value: date) -> None:
        if not isinstance(value, date):
            raise ValidationError("Hire date must be a date.")
        self._hire_date = value

    @property
    def salary(self) -> Decimal:
        return self._salary

    @salary.setter
    def salary(self, value: Decimal | int | float | str) -> None:
        amount = to_decimal(value, "Salary")
        if amount < 0:
            raise ValidationError("Salary must be non-negative.")
        self._salary = amount

    @property
    def manager(self) -> "Employee | None":
        return self._manager

    @manager.setter
    def manager(self, value: "Employee | None") -> None:
        if value is None:
            self._manager, self._manager_id = None, None
            return
        self._ensure_not_circular(value)
        self._manager = value
        self._manager_id = value.employee_id

    @property
    def manager_id(self) -> int | None:
        return self._manager.employee_id if self._manager is not None else self._manager_id

    @manager_id.setter
    def manager_id(self, value: int | None) -> None:
        if value is not None and self._employee_id is not None and value == self._employee_id:
            raise CircularReportingError("An employee cannot be their own manager.")
        if self._manager is not None and self._manager.employee_id != value:
            self._manager = None
        self._manager_id = value

    @property
    def leave_requests(self) -> list["LeaveRequest"]:
        return list(self._leave_requests)

    # ------------------------------------------------- polymorphic behaviour
    @property
    def role(self) -> str:
        return self.ROLE

    def leave_entitlement(self, leave_type: str) -> int | None:
        """Yearly entitlement for a leave type (``None`` means unlimited)."""
        if leave_type not in LEAVE_ENTITLEMENTS:
            raise InvalidLeaveRequestError(
                f"Unknown leave type {leave_type!r}. Valid types: {', '.join(LEAVE_TYPES)}."
            )
        return LEAVE_ENTITLEMENTS[leave_type]

    def overtime_multiplier(self) -> Decimal:
        return self.OVERTIME_MULTIPLIER

    def monthly_base_pay(self, currency: str = "INR") -> Money:
        return Money(self._salary / 12, currency)

    def get_direct_reports(self) -> list["Employee"]:
        """A regular employee has no direct reports (overridden by Manager)."""
        return []

    # ------------------------------------------------------- domain methods
    def request_leave(self, leave_request: "LeaveRequest") -> "LeaveRequest":
        """Attach a new leave request to this employee after checking for overlaps.

        Raises InvalidLeaveRequestError if it overlaps an already-approved leave.
        """
        leave_request.employee = self
        leave_request.validate()
        for existing in self._leave_requests:
            if existing is not leave_request and existing.is_approved and existing.overlaps(leave_request):
                raise InvalidLeaveRequestError(
                    f"Requested leave {leave_request.period} overlaps approved leave "
                    f"#{existing.leave_id} ({existing.period})."
                )
        if leave_request not in self._leave_requests:
            self._leave_requests.append(leave_request)
        return leave_request

    def attach_leave_history(self, requests: list["LeaveRequest"]) -> None:
        """Load already-persisted leave requests (used by the service layer)."""
        self._leave_requests = list(requests)

    # ----------------------------------------------------------- validation
    def _ensure_not_circular(self, new_manager: "Employee") -> None:
        if new_manager is self or (
            self._employee_id is not None and new_manager.employee_id == self._employee_id
        ):
            raise CircularReportingError("An employee cannot be their own manager.")
        seen: set[int] = set()
        current: Employee | None = new_manager
        while current is not None and id(current) not in seen:
            seen.add(id(current))
            if current is self or (
                self._employee_id is not None and current.employee_id == self._employee_id
            ):
                raise CircularReportingError(
                    f"Assigning {new_manager.full_name or new_manager.employee_id} as manager of "
                    f"{self.full_name or self._employee_id} would create a reporting cycle."
                )
            current = current.manager

    def validate(self) -> None:
        self.first_name = self._first_name
        self.last_name = self._last_name
        self.email = self._email
        self.salary = self._salary
        if self.manager_id is not None and self.manager_id == self._employee_id:
            raise CircularReportingError("An employee cannot be their own manager.")

    def describe(self) -> str:
        mgr = f", reports to #{self.manager_id}" if self.manager_id else ""
        return (
            f"[{self.role}] #{self._employee_id} {self.full_name} <{self._email}> "
            f"dept {self._department_id}, salary {self._salary:,.2f}{mgr}"
        )

    def __repr__(self) -> str:
        return f"{type(self).__name__}(employee_id={self._employee_id!r}, name={self.full_name!r})"
