"""IPerformanceReviewService - contract for performance reviews."""

from __future__ import annotations

from abc import ABC, abstractmethod

from entity import PerformanceReview


class IPerformanceReviewService(ABC):
    # ------------------------------------------------------------- CRUD (5)
    @abstractmethod
    def get_performance_review_by_id(self, performance_review_id: int) -> PerformanceReview: ...

    @abstractmethod
    def get_all_performance_reviews(self) -> list[PerformanceReview]: ...

    @abstractmethod
    def add_performance_review(self, performance_review_data: PerformanceReview) -> int: ...

    @abstractmethod
    def update_performance_review(self, performance_review_data: PerformanceReview) -> PerformanceReview: ...

    @abstractmethod
    def delete_performance_review(self, performance_review_id: int) -> bool: ...

    # --------------------------------------------------- domain operations
    @abstractmethod
    def submit(self, review: PerformanceReview) -> int:
        """Validate the rating and reject a second review in the same cycle (DuplicateReviewError)."""

    @abstractmethod
    def get_review_completion_rate(self, year: int) -> float:
        """Percentage of employees with a review in the given cycle."""
