"""Small, genuinely immutable value objects (frozen dataclasses)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from exception import InvalidLeaveRequestError, ValidationError

_CENT = Decimal("0.01")


@dataclass(frozen=True, slots=True)
class Money:
    """An amount of money in a currency. Arithmetic returns new instances."""

    amount: Decimal
    currency: str = "INR"

    def __post_init__(self) -> None:
        # frozen dataclass: normalise through object.__setattr__
        object.__setattr__(self, "amount", Decimal(str(self.amount)).quantize(_CENT, ROUND_HALF_UP))
        if not self.currency or len(self.currency) != 3:
            raise ValidationError(f"Invalid currency code: {self.currency!r}")

    @classmethod
    def zero(cls, currency: str = "INR") -> "Money":
        return cls(Decimal("0"), currency)

    def _check(self, other: "Money") -> None:
        if not isinstance(other, Money):
            raise TypeError("Money can only be combined with Money")
        if other.currency != self.currency:
            raise ValidationError(f"Currency mismatch: {self.currency} vs {other.currency}")

    def __add__(self, other: "Money") -> "Money":
        self._check(other)
        return Money(self.amount + other.amount, self.currency)

    def __sub__(self, other: "Money") -> "Money":
        self._check(other)
        return Money(self.amount - other.amount, self.currency)

    def __mul__(self, factor: Decimal | int | float) -> "Money":
        return Money(self.amount * Decimal(str(factor)), self.currency)

    __rmul__ = __mul__

    def __lt__(self, other: "Money") -> bool:
        self._check(other)
        return self.amount < other.amount

    def is_negative(self) -> bool:
        return self.amount < 0

    def __str__(self) -> str:
        return f"{self.currency} {self.amount:,.2f}"


@dataclass(frozen=True, slots=True)
class DateRange:
    """An inclusive range of calendar dates, e.g. a leave period."""

    start: date
    end: date

    def __post_init__(self) -> None:
        if self.start is None or self.end is None:
            raise InvalidLeaveRequestError("Start date and end date are both required.")
        if self.end < self.start:
            raise InvalidLeaveRequestError(
                f"End date {self.end} must not be before start date {self.start}."
            )

    def overlaps(self, other: "DateRange") -> bool:
        return self.start <= other.end and other.start <= self.end

    def contains(self, day: date) -> bool:
        return self.start <= day <= self.end

    @property
    def calendar_days(self) -> int:
        return (self.end - self.start).days + 1

    @property
    def working_days(self) -> int:
        """Number of Monday-Friday days in the range (leave is charged on working days)."""
        return sum(
            1
            for offset in range(self.calendar_days)
            if (self.start + timedelta(days=offset)).weekday() < 5
        )

    def __str__(self) -> str:
        return f"{self.start:%Y-%m-%d} to {self.end:%Y-%m-%d}"
