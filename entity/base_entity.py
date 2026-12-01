"""Abstract base class shared by every WorkHub domain class."""

from __future__ import annotations

from abc import ABC, abstractmethod


class BaseEntity(ABC):
    """Common supertype for all entities.

    Each subclass overrides :meth:`describe` and :meth:`validate`. Code that loops
    over a ``list[BaseEntity]`` calls these methods without any ``isinstance``
    checks - Python dispatches to the right override at runtime (polymorphism).
    """

    @property
    @abstractmethod
    def entity_id(self) -> int | None:
        """Primary-key value (``None`` until the row has been persisted)."""

    @abstractmethod
    def describe(self) -> str:
        """One-line, human-readable summary of the entity."""

    @abstractmethod
    def validate(self) -> None:
        """Re-check all business rules; raise a WorkHub exception if one fails."""

    def __str__(self) -> str:
        return self.describe()

    def __eq__(self, other: object) -> bool:
        if type(self) is not type(other):
            return NotImplemented
        if self.entity_id is None:
            return self is other
        return self.entity_id == other.entity_id  # type: ignore[attr-defined]

    def __hash__(self) -> int:
        if self.entity_id is None:
            return id(self)
        return hash((type(self).__name__, self.entity_id))
