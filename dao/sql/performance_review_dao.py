"""SQL Server DAO for the PerformanceReview table."""

from __future__ import annotations

from datetime import date
from typing import Any

from dao.interfaces.dao_contracts import IPerformanceReviewDao
from dao.sql.base_sql_dao import BaseSqlDao
from entity import PerformanceReview


class PerformanceReviewDao(BaseSqlDao[PerformanceReview], IPerformanceReviewDao):
    TABLE = "PerformanceReview"
    ID_COLUMN = "ReviewID"
    COLUMNS = ("EmployeeID", "ReviewerID", "ReviewDate", "Rating", "Comments")

    def _to_entity(self, row: Any) -> PerformanceReview:
        return PerformanceReview(review_id=row[0], employee_id=row[1], reviewer_id=row[2],
                                 review_date=row[3], rating=row[4], comments=row[5] or "")

    def _to_params(self, entity: PerformanceReview) -> tuple[Any, ...]:
        return (entity.employee_id, entity.reviewer_id, entity.review_date, entity.rating,
                entity.comments or None)

    def _get_id(self, entity: PerformanceReview) -> int | None:
        return entity.review_id

    def find_by_employee(self, employee_id: int) -> list[PerformanceReview]:
        return self._find_where("EmployeeID = ?", (employee_id,), "ReviewDate")

    def find_by_cycle(self, year: int) -> list[PerformanceReview]:
        # Range predicate (not YEAR(ReviewDate)) so the index can be used.
        return self._find_where("ReviewDate >= ? AND ReviewDate < ?",
                                (date(year, 1, 1), date(year + 1, 1, 1)), "EmployeeID")

    def clear_reviewer(self, reviewer_id: int) -> int:
        return self._db.execute("UPDATE dbo.PerformanceReview SET ReviewerID = NULL WHERE ReviewerID = ?",
                                (reviewer_id,))
