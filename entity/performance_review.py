"""PerformanceReview entity."""

from __future__ import annotations

from datetime import date

from entity.base_entity import BaseEntity
from entity.employee import Employee
from exception import ValidationError

MIN_RATING, MAX_RATING = 1, 5


class PerformanceReview(BaseEntity):
    """A performance review of one employee by a reviewer (usually their manager).

    Business rule: rating must be between 1 and 5 inclusive. The review cycle is
    the calendar year of the review date.
    """

    def __init__(
        self,
        review_id: int | None = None,
        employee: Employee | None = None,
        reviewer: Employee | None = None,
        rating: int | None = None,
        comments: str = "",
        review_date: date | None = None,
        employee_id: int | None = None,
        reviewer_id: int | None = None,
    ) -> None:
        self._review_id = review_id
        self._employee: Employee | None = employee
        self._employee_id = employee.employee_id if employee is not None else employee_id
        self._reviewer: Employee | None = reviewer
        self._reviewer_id = reviewer.employee_id if reviewer is not None else reviewer_id
        self._review_date = review_date or date.today()
        self._rating: int | None = None
        self._comments = ""
        self._submitted = False
        if rating is not None:
            self.rating = rating
        self.comments = comments

    @property
    def entity_id(self) -> int | None:
        return self._review_id

    @property
    def review_id(self) -> int | None:
        return self._review_id

    @review_id.setter
    def review_id(self, value: int | None) -> None:
        self._review_id = value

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
    def reviewer(self) -> Employee | None:
        return self._reviewer

    @reviewer.setter
    def reviewer(self, value: Employee | None) -> None:
        self._reviewer = value
        self._reviewer_id = value.employee_id if value is not None else None

    @property
    def reviewer_id(self) -> int | None:
        return self._reviewer.employee_id if self._reviewer is not None else self._reviewer_id

    @reviewer_id.setter
    def reviewer_id(self, value: int | None) -> None:
        if self._reviewer is not None and self._reviewer.employee_id != value:
            self._reviewer = None
        self._reviewer_id = value

    @property
    def review_date(self) -> date:
        return self._review_date

    @review_date.setter
    def review_date(self, value: date) -> None:
        if not isinstance(value, date):
            raise ValidationError("Review date must be a date.")
        self._review_date = value

    @property
    def review_cycle(self) -> int:
        return self._review_date.year

    @property
    def rating(self) -> int | None:
        return self._rating

    @rating.setter
    def rating(self, value: int) -> None:
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValidationError(f"Rating must be a whole number, got {value!r}.")
        if not MIN_RATING <= value <= MAX_RATING:
            raise ValidationError(f"Rating must be between {MIN_RATING} and {MAX_RATING} inclusive (got {value}).")
        self._rating = value

    @property
    def comments(self) -> str:
        return self._comments

    @comments.setter
    def comments(self, value: str) -> None:
        value = (value or "").strip()
        if len(value) > 500:
            raise ValidationError("Comments must be at most 500 characters.")
        self._comments = value

    @property
    def is_submitted(self) -> bool:
        return self._submitted

    def validate(self) -> None:
        if self.employee_id is None:
            raise ValidationError("A review must be for an employee.")
        if self._rating is None:
            raise ValidationError("A rating between 1 and 5 is required.")
        self.rating = self._rating
        if self.reviewer_id is not None and self.reviewer_id == self.employee_id:
            raise ValidationError("An employee cannot review themselves.")

    def submit(self) -> "PerformanceReview":
        """Validate and mark the review as submitted."""
        self.validate()
        self._submitted = True
        return self

    def describe(self) -> str:
        return (f"[Review] #{self._review_id} employee {self.employee_id} by {self.reviewer_id} "
                f"on {self._review_date}: rating {self._rating}/5 - {self._comments}")

    def __repr__(self) -> str:
        return f"PerformanceReview(review_id={self._review_id!r}, employee_id={self.employee_id!r}, rating={self._rating!r})"
