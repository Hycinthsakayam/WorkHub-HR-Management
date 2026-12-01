"""PerformanceReviewService - implements IPerformanceReviewService."""

from __future__ import annotations

from typing import Any

from dao.base_service import BaseService
from dao.interfaces import IEmployeeDao, IPerformanceReviewDao, IPerformanceReviewService
from entity import PerformanceReview
from exception import DuplicateReviewError, EmployeeNotFoundError


class PerformanceReviewService(BaseService, IPerformanceReviewService):
    """Review cycle = calendar year of the review date; one review per employee per cycle."""

    connection: Any = None

    def __init__(
        self,
        review_dao: IPerformanceReviewDao | None = None,
        employee_dao: IEmployeeDao | None = None,
        connection: Any = None,
    ) -> None:
        super().__init__(connection)
        if review_dao is None or employee_dao is None:
            from dao.sql import EmployeeDao, PerformanceReviewDao
            review_dao = review_dao or PerformanceReviewDao(self._db)
            employee_dao = employee_dao or EmployeeDao(self._db)
        self._review_dao: IPerformanceReviewDao = review_dao
        self._employee_dao: IEmployeeDao = employee_dao

    # ---------------------------------------------------------------- helpers
    def _ensure_employee(self, employee_id: int | None) -> None:
        if employee_id is None or self._employee_dao.find_by_id(employee_id) is None:
            raise EmployeeNotFoundError(employee_id)

    def _ensure_not_duplicate(self, review: PerformanceReview) -> None:
        for existing in self._review_dao.find_by_employee(review.employee_id):
            if existing.review_cycle == review.review_cycle and existing.review_id != review.review_id:
                raise DuplicateReviewError(
                    f"Employee #{review.employee_id} already has review #{existing.review_id} "
                    f"in the {review.review_cycle} review cycle."
                )

    def _find_or_raise(self, review_id: int) -> PerformanceReview:
        return self._require(self._review_dao.find_by_id(review_id), "Performance review", review_id)

    # ------------------------------------------------------------------ CRUD
    def get_performance_review_by_id(self, performance_review_id: int) -> PerformanceReview:
        with self._unit_of_work("load the performance review"):
            return self._find_or_raise(performance_review_id)

    def get_all_performance_reviews(self) -> list[PerformanceReview]:
        with self._unit_of_work("list performance reviews"):
            return self._review_dao.find_all()

    def add_performance_review(self, performance_review_data: PerformanceReview) -> int:
        return self.submit(performance_review_data)

    def update_performance_review(self, performance_review_data: PerformanceReview) -> PerformanceReview:
        performance_review_data.validate()
        with self._unit_of_work("update the performance review"):
            self._find_or_raise(performance_review_data.review_id)
            self._ensure_employee(performance_review_data.employee_id)
            if performance_review_data.reviewer_id is not None:
                self._ensure_employee(performance_review_data.reviewer_id)
            self._ensure_not_duplicate(performance_review_data)
            self._review_dao.update(performance_review_data)
            return performance_review_data

    def delete_performance_review(self, performance_review_id: int) -> bool:
        with self._unit_of_work("delete the performance review"):
            self._find_or_raise(performance_review_id)
            return self._review_dao.delete(performance_review_id)

    # ---------------------------------------------------------- domain ops
    def submit(self, review: PerformanceReview) -> int:
        review.submit()                 # ValidationError for rating outside 1..5 / self-review
        with self._unit_of_work("submit the performance review"):
            self._ensure_employee(review.employee_id)
            if review.reviewer_id is not None:
                self._ensure_employee(review.reviewer_id)
            self._ensure_not_duplicate(review)
            new_id = self._review_dao.insert(review)
            review.review_id = new_id
            return new_id

    def get_review_completion_rate(self, year: int) -> float:
        with self._unit_of_work("calculate review completion"):
            employee_ids = {e.employee_id for e in self._employee_dao.find_all()}
            if not employee_ids:
                return 0.0
            reviewed = {r.employee_id for r in self._review_dao.find_by_cycle(year)} & employee_ids
            return round(100.0 * len(reviewed) / len(employee_ids), 2)
