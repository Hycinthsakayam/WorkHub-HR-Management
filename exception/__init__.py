"""User-defined exceptions for WorkHub (Python track: suffix ``Error``).

The seven exceptions required by the case study (Section 4.7) all derive from
:class:`WorkHubError`, so the console can catch any domain problem in one place.
Three small supporting exceptions cover generic validation, missing non-employee
records and wrapped database errors.
"""

from __future__ import annotations


class WorkHubError(Exception):
    """Base class for every WorkHub domain exception."""


# --------------------------------------------------------------------------
# Supporting exceptions
# --------------------------------------------------------------------------
class ValidationError(WorkHubError, ValueError):
    """A simple field rule was violated (e.g. negative salary, rating out of range)."""


class RecordNotFoundError(WorkHubError):
    """A lookup was performed for a record that does not exist."""

    def __init__(self, entity_name: str, record_id: object) -> None:
        self.entity_name = entity_name
        self.record_id = record_id
        super().__init__(f"{entity_name} with ID {record_id} was not found.")


class DataAccessError(WorkHubError):
    """A low-level database / driver error, wrapped with ``raise ... from e``."""


# --------------------------------------------------------------------------
# The seven exceptions from Section 4.7
# --------------------------------------------------------------------------
class InvalidLeaveRequestError(WorkHubError):
    """EndDate is before StartDate, or the range overlaps an already-approved leave."""


class InsufficientLeaveBalanceError(WorkHubError):
    """A leave request exceeds the employee's remaining balance for that leave type."""

    def __init__(self, leave_type: str, requested_days: int, remaining_days: int) -> None:
        self.leave_type = leave_type
        self.requested_days = requested_days
        self.remaining_days = remaining_days
        super().__init__(
            f"Insufficient {leave_type} leave balance: requested {requested_days} day(s), "
            f"remaining {remaining_days} day(s)."
        )


class InvalidTimesheetError(WorkHubError):
    """HoursWorked for a single day exceeds 24 or is negative."""


class UnauthorizedApprovalError(WorkHubError):
    """A leave approval was attempted by someone who is not the requester's manager."""


class DuplicateReviewError(WorkHubError):
    """A second performance review was submitted for an employee in the same cycle."""


class EmployeeNotFoundError(RecordNotFoundError):
    """A lookup was performed for an employee ID that does not exist."""

    def __init__(self, employee_id: object) -> None:
        super().__init__("Employee", employee_id)
        self.employee_id = employee_id


class CircularReportingError(WorkHubError):
    """A manager assignment would make an employee their own (indirect) manager."""


__all__ = [
    "WorkHubError",
    "ValidationError",
    "RecordNotFoundError",
    "DataAccessError",
    "InvalidLeaveRequestError",
    "InsufficientLeaveBalanceError",
    "InvalidTimesheetError",
    "UnauthorizedApprovalError",
    "DuplicateReviewError",
    "EmployeeNotFoundError",
    "CircularReportingError",
]
