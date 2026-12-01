"""TC01, TC02, TC04, TC10 - leave requests, balance and approval."""

from __future__ import annotations

import unittest
from datetime import date

from dao.leave_request_service import LeaveRequestService
from entity import APPROVED, PENDING, LeaveRequest, Manager
from exception import (
    InsufficientLeaveBalanceError,
    InvalidLeaveRequestError,
    UnauthorizedApprovalError,
)
from tests.support import (
    make_employee,
    make_leave,
    mock_connection,
    mock_employee_dao,
    mock_leave_dao,
)


class LeaveServiceTestCase(unittest.TestCase):
    """Employee #9 reports to manager #4 and has 5 approved Annual days in 2026 (15 remaining)."""

    def setUp(self) -> None:
        self.manager = make_employee(4, manager_id=1, cls=Manager)
        self.employee = make_employee(9, manager_id=4)
        self.other_manager = make_employee(5, manager_id=1, cls=Manager)
        self.employee_dao = mock_employee_dao(self.manager, self.employee, self.other_manager)
        self.approved = make_leave(1, 9, date(2026, 3, 9), date(2026, 3, 13), APPROVED)   # Mon-Fri = 5 days
        self.pending = make_leave(3, 9, date(2026, 12, 21), date(2026, 12, 24), PENDING)  # 4 days
        self.leave_dao = mock_leave_dao()
        self.leave_dao.find_by_employee.return_value = [self.approved, self.pending]
        self.leave_dao.find_by_id.side_effect = {1: self.approved, 3: self.pending}.get
        self.leave_dao.insert.return_value = 42
        self.connection = mock_connection()
        self.service = LeaveRequestService(self.leave_dao, self.employee_dao, self.connection)


class TC01InvalidLeaveRequestTests(LeaveServiceTestCase):
    def test_end_date_before_start_date_raises(self) -> None:
        with self.assertRaises(InvalidLeaveRequestError):
            LeaveRequest(employee_id=9, start_date=date(2026, 5, 10), end_date=date(2026, 5, 1))

    def test_overlap_with_approved_leave_is_rejected_before_persistence(self) -> None:
        request = make_leave(None, 9, date(2026, 3, 12), date(2026, 3, 16))
        with self.assertRaises(InvalidLeaveRequestError):
            self.service.request_leave(request)
        self.leave_dao.insert.assert_not_called()
        self.connection.rollback.assert_called_once()

    def test_valid_non_overlapping_request_is_saved_as_pending(self) -> None:
        request = make_leave(None, 9, date(2026, 7, 6), date(2026, 7, 7), status=APPROVED)
        new_id = self.service.request_leave(request)
        self.assertEqual(new_id, 42)
        self.assertEqual(request.status, PENDING)
        self.leave_dao.insert.assert_called_once_with(request)
        self.connection.commit.assert_called_once()


class TC02InsufficientLeaveBalanceTests(LeaveServiceTestCase):
    def test_request_exceeding_balance_raises_with_remaining_balance(self) -> None:
        request = make_leave(None, 9, date(2026, 12, 1), date(2026, 12, 31))   # 23 working days
        with self.assertRaises(InsufficientLeaveBalanceError) as ctx:
            self.service.request_leave(request)
        self.assertEqual(ctx.exception.remaining_days, 15)
        self.assertEqual(ctx.exception.requested_days, 23)
        self.assertIn("remaining 15 day(s)", str(ctx.exception))
        self.leave_dao.insert.assert_not_called()

    def test_request_within_balance_does_not_raise(self) -> None:
        request = make_leave(None, 9, date(2026, 11, 2), date(2026, 11, 13))   # 10 working days <= 15
        self.assertEqual(self.service.request_leave(request), 42)

    def test_manager_entitlement_is_higher_polymorphically(self) -> None:
        self.leave_dao.find_by_employee.return_value = []
        self.assertEqual(self.service.get_leave_balance(9, "Annual", 2026), 20)
        self.assertEqual(self.service.get_leave_balance(4, "Annual", 2026), 25)
        self.assertIsNone(self.service.get_leave_balance(9, "Unpaid", 2026))


class TC04UnauthorizedApprovalTests(LeaveServiceTestCase):
    def test_approval_by_someone_who_is_not_the_manager_raises(self) -> None:
        with self.assertRaises(UnauthorizedApprovalError):
            self.service.approve_leave(3, 5)
        self.assertEqual(self.pending.status, PENDING)
        self.leave_dao.update.assert_not_called()

    def test_manager_entity_rejects_unrelated_employee(self) -> None:
        outsider = Manager(6, "Ananya", "Desai", "ananya@ferrovia.com")
        with self.assertRaises(UnauthorizedApprovalError):
            outsider.approve_leave(self.pending)

    def test_requesters_manager_may_approve(self) -> None:
        self.manager.add_direct_report(self.employee)
        self.manager.approve_leave(self.pending)          # does not raise
        self.assertEqual(self.pending.status, APPROVED)


class TC10ServiceApprovalWithMockedDaoTests(LeaveServiceTestCase):
    def test_approval_is_saved_once_and_balance_is_updated(self) -> None:
        before = self.service.get_leave_balance(9, "Annual", 2026)
        remaining = self.service.approve_leave(3, 4)
        after = self.service.get_leave_balance(9, "Annual", 2026)

        self.assertEqual(before, 15)
        self.assertEqual(remaining, 11)
        self.assertEqual(after, 11)
        self.assertEqual(self.pending.status, APPROVED)
        self.leave_dao.update.assert_called_once_with(self.pending)
        self.connection.rollback.assert_not_called()

    def test_already_approved_request_cannot_be_approved_again(self) -> None:
        with self.assertRaises(InvalidLeaveRequestError):
            self.service.approve_leave(1, 4)
        self.leave_dao.update.assert_not_called()


if __name__ == "__main__":
    unittest.main()
