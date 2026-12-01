"""LeaveRequest entity."""

from __future__ import annotations

from datetime import date

from entity.base_entity import BaseEntity
from entity.employee import LEAVE_TYPES, Employee
from entity.value_objects import DateRange
from exception import InvalidLeaveRequestError

PENDING, APPROVED, REJECTED, CANCELLED = "Pending", "Approved", "Rejected", "Cancelled"
LEAVE_STATUSES: tuple[str, ...] = (PENDING, APPROVED, REJECTED, CANCELLED)


class LeaveRequest(BaseEntity):
    """A request for leave by one employee (many-to-one with Employee).

    Business rules:
      * end date must not be before start date (InvalidLeaveRequestError);
      * only a Pending request can be approved or rejected.
    """

    def __init__(
        self,
        leave_id: int | None = None,
        employee: Employee | None = None,
        leave_type: str = "Annual",
        start_date: date | None = None,
        end_date: date | None = None,
        status: str = PENDING,
        employee_id: int | None = None,
    ) -> None:
        self._leave_id = leave_id
        self._employee: Employee | None = employee
        self._employee_id = employee.employee_id if employee is not None else employee_id
        self._leave_type = ""
        self._status = ""
        self.leave_type = leave_type
        self.status = status
        self._start_date = start_date
        self._end_date = end_date
        if start_date is not None and end_date is not None:
            DateRange(start_date, end_date)          # raises if end < start

    # ----------------------------------------------------------- properties
    @property
    def entity_id(self) -> int | None:
        return self._leave_id

    @property
    def leave_id(self) -> int | None:
        return self._leave_id

    @leave_id.setter
    def leave_id(self, value: int | None) -> None:
        self._leave_id = value

    @property
    def employee(self) -> Employee | None:
        return self._employee

    @employee.setter
    def employee(self, value: Employee | None) -> None:
        self._employee = value
        if value is not None:
            self._employee_id = value.employee_id

    @property
    def employee_id(self) -> int | None:
        return self._employee.employee_id if self._employee is not None else self._employee_id

    @employee_id.setter
    def employee_id(self, value: int | None) -> None:
        if self._employee is not None and self._employee.employee_id != value:
            self._employee = None
        self._employee_id = value

    @property
    def leave_type(self) -> str:
        return self._leave_type

    @leave_type.setter
    def leave_type(self, value: str) -> None:
        normalised = (value or "").strip().capitalize()
        if normalised not in LEAVE_TYPES:
            raise InvalidLeaveRequestError(
                f"Unknown leave type {value!r}. Valid types: {', '.join(LEAVE_TYPES)}."
            )
        self._leave_type = normalised

    @property
    def start_date(self) -> date | None:
        return self._start_date

    @start_date.setter
    def start_date(self, value: date) -> None:
        if self._end_date is not None:
            DateRange(value, self._end_date)
        self._start_date = value

    @property
    def end_date(self) -> date | None:
        return self._end_date

    @end_date.setter
    def end_date(self, value: date) -> None:
        if self._start_date is not None:
            DateRange(self._start_date, value)
        self._end_date = value

    def set_dates(self, start_date: date, end_date: date) -> None:
        """Change both dates at once (avoids a false failure from the single setters)."""
        DateRange(start_date, end_date)
        self._start_date, self._end_date = start_date, end_date

    @property
    def status(self) -> str:
        return self._status

    @status.setter
    def status(self, value: str) -> None:
        normalised = (value or "").strip().capitalize()
        if normalised not in LEAVE_STATUSES:
            raise InvalidLeaveRequestError(
                f"Unknown status {value!r}. Valid statuses: {', '.join(LEAVE_STATUSES)}."
            )
        self._status = normalised

    @property
    def period(self) -> DateRange:
        return DateRange(self._start_date, self._end_date)  # type: ignore[arg-type]

    @property
    def is_pending(self) -> bool:
        return self._status == PENDING

    @property
    def is_approved(self) -> bool:
        return self._status == APPROVED

    # -------------------------------------------------------- domain methods
    def _transition(self, new_status: str) -> None:
        if self._status != PENDING:
            raise InvalidLeaveRequestError(
                f"Leave request #{self._leave_id} is already {self._status}; "
                f"only a Pending request can be {new_status.lower()}."
            )
        self._status = new_status

    def approve(self) -> None:
        self._transition(APPROVED)

    def reject(self) -> None:
        self._transition(REJECTED)

    def calculate_days(self) -> int:
        """Number of working days (Mon-Fri) charged for this leave."""
        return self.period.working_days

    def overlaps(self, other: "LeaveRequest") -> bool:
        return self.period.overlaps(other.period)

    def includes(self, day: date) -> bool:
        return self.period.contains(day)

    def validate(self) -> None:
        if self.employee_id is None:
            raise InvalidLeaveRequestError("A leave request must belong to an employee.")
        _ = self.period    # raises InvalidLeaveRequestError on missing / reversed dates

    def describe(self) -> str:
        dates = f"{self._start_date} to {self._end_date}"
        return (f"[Leave] #{self._leave_id} employee {self.employee_id} {self._leave_type} "
                f"{dates} ({self.calculate_days() if self._start_date and self._end_date else 0} "
                f"working day(s)) - {self._status}")

    def __repr__(self) -> str:
        return f"LeaveRequest(leave_id={self._leave_id!r}, employee_id={self.employee_id!r}, status={self._status!r})"
