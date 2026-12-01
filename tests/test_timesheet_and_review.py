"""TC03 (timesheet hours), TC05 (duplicate review), TC06 (rating boundaries)."""

from __future__ import annotations

import unittest
from datetime import date
from decimal import Decimal

from dao.performance_review_service import PerformanceReviewService
from dao.timesheet_service import TimesheetService
from entity import PerformanceReview, Timesheet
from exception import DuplicateReviewError, InvalidTimesheetError, ValidationError
from tests.support import (
    make_employee,
    make_review,
    make_timesheet,
    mock_connection,
    mock_employee_dao,
    mock_review_dao,
    mock_timesheet_dao,
)


class TC03TimesheetHoursTests(unittest.TestCase):
    def setUp(self) -> None:
        self.timesheet_dao = mock_timesheet_dao()
        self.timesheet_dao.insert.return_value = 7
        self.service = TimesheetService(self.timesheet_dao, mock_employee_dao(make_employee(9)), mock_connection())

    def test_hours_boundaries_data_driven(self) -> None:
        cases = [("-1", False), ("0", True), ("24", True), ("24.5", False)]
        for hours, accepted in cases:
            with self.subTest(hours=hours):
                if accepted:
                    sheet = Timesheet(employee_id=9, work_date=date(2026, 11, 2), hours_worked=Decimal(hours))
                    sheet.validate_hours()
                    self.assertEqual(sheet.hours_worked, Decimal(hours))
                else:
                    with self.assertRaises(InvalidTimesheetError):
                        Timesheet(employee_id=9, work_date=date(2026, 11, 2), hours_worked=Decimal(hours))

    def test_service_submit_accepts_24_hours(self) -> None:
        self.assertEqual(self.service.submit(make_timesheet(9, date(2026, 11, 2), "24")), 7)
        self.timesheet_dao.insert.assert_called_once()

    def test_daily_total_over_24_is_rejected_before_persistence(self) -> None:
        self.timesheet_dao.find_by_employee_and_date.return_value = [make_timesheet(9, date(2026, 11, 2), "8", timesheet_id=1)]
        with self.assertRaises(InvalidTimesheetError):
            self.service.submit(make_timesheet(9, date(2026, 11, 2), "16.5"))
        self.timesheet_dao.insert.assert_not_called()

    def test_overtime_cannot_exceed_hours_worked(self) -> None:
        sheet = make_timesheet(9, date(2026, 11, 2), "8", overtime="9")
        with self.assertRaises(InvalidTimesheetError):
            self.service.submit(sheet)
        self.timesheet_dao.insert.assert_not_called()


class TC05DuplicateReviewTests(unittest.TestCase):
    def setUp(self) -> None:
        self.review_dao = mock_review_dao()
        self.review_dao.find_by_employee.return_value = [make_review(22, 9, date(2026, 10, 15))]
        self.review_dao.insert.return_value = 50
        employees = mock_employee_dao(make_employee(4), make_employee(9, manager_id=4))
        self.service = PerformanceReviewService(self.review_dao, employees, mock_connection())

    def test_second_review_in_same_cycle_raises(self) -> None:
        with self.assertRaises(DuplicateReviewError):
            self.service.submit(make_review(None, 9, date(2026, 11, 19)))
        self.review_dao.insert.assert_not_called()

    def test_review_in_a_new_cycle_is_accepted(self) -> None:
        self.assertEqual(self.service.submit(make_review(None, 9, date(2027, 1, 15))), 50)
        self.review_dao.insert.assert_called_once()


class TC06RatingBoundaryTests(unittest.TestCase):
    def test_ratings_data_driven_only_1_to_5_accepted(self) -> None:
        for rating, accepted in [(0, False), (1, True), (5, True), (6, False)]:
            with self.subTest(rating=rating):
                if accepted:
                    review = PerformanceReview(employee_id=9, reviewer_id=4, rating=rating).submit()
                    self.assertTrue(review.is_submitted)
                else:
                    with self.assertRaises(ValidationError):
                        PerformanceReview(employee_id=9, reviewer_id=4, rating=rating).submit()

    def test_review_without_rating_cannot_be_submitted(self) -> None:
        with self.assertRaises(ValidationError):
            PerformanceReview(employee_id=9, reviewer_id=4).submit()


if __name__ == "__main__":
    unittest.main()
