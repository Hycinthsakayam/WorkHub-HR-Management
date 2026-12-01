"""TC07 (circular reporting) and TC08 (employee not found), plus transaction behaviour."""

from __future__ import annotations

import unittest

from dao.employee_service import EmployeeService
from entity import Manager
from exception import CircularReportingError, DataAccessError, EmployeeNotFoundError, ValidationError
from tests.support import make_employee, mock_connection, mock_employee_dao, mock_review_dao


class EmployeeServiceTestCase(unittest.TestCase):
    """Hierarchy: 1 (top) <- 23 <- 24, and 1 <- 5."""

    def setUp(self) -> None:
        self.top = make_employee(1)
        self.mid = make_employee(23, manager_id=1)
        self.leaf = make_employee(24, manager_id=23)
        self.other = make_employee(5, manager_id=1)
        self.employee_dao = mock_employee_dao(self.top, self.mid, self.leaf, self.other)
        self.review_dao = mock_review_dao()
        self.connection = mock_connection()
        self.service = EmployeeService(self.employee_dao, self.review_dao, self.connection)


class TC07CircularReportingTests(EmployeeServiceTestCase):
    def test_assignment_creating_a_cycle_raises(self) -> None:
        with self.assertRaises(CircularReportingError):
            self.service.assign_manager(1, 24)            # 24 -> 23 -> 1 already
        self.employee_dao.update_manager.assert_not_called()

    def test_employee_cannot_be_own_manager_in_service(self) -> None:
        with self.assertRaises(CircularReportingError):
            self.service.assign_manager(24, 24)

    def test_employee_cannot_be_own_manager_in_entity(self) -> None:
        employee = make_employee(9)
        with self.assertRaises(CircularReportingError):
            employee.manager_id = 9
        with self.assertRaises(CircularReportingError):
            employee.manager = employee

    def test_entity_detects_indirect_cycle(self) -> None:
        boss = Manager(1, "A", "Boss", "a@x.com")
        lead = Manager(2, "B", "Lead", "b@x.com")
        boss.add_direct_report(lead)
        with self.assertRaises(CircularReportingError):
            lead.add_direct_report(boss)

    def test_valid_assignment_does_not_raise(self) -> None:
        employee = self.service.assign_manager(24, 5)
        self.assertEqual(employee.manager_id, 5)
        self.employee_dao.update_manager.assert_called_once_with(24, 5)


class TC08EmployeeNotFoundTests(EmployeeServiceTestCase):
    def test_unknown_id_raises_with_correct_message(self) -> None:
        with self.assertRaises(EmployeeNotFoundError) as ctx:
            self.service.get_employee_by_id(999)
        self.assertEqual(str(ctx.exception), "Employee with ID 999 was not found.")
        self.assertEqual(ctx.exception.employee_id, 999)

    def test_assigning_unknown_manager_raises_not_found(self) -> None:
        with self.assertRaisesRegex(EmployeeNotFoundError, r"^Employee with ID 777 was not found\.$"):
            self.service.assign_manager(24, 777)

    def test_existing_id_does_not_raise(self) -> None:
        self.assertIs(self.service.get_employee_by_id(23), self.mid)


class EmployeeServiceRuleTests(EmployeeServiceTestCase):
    def test_negative_salary_is_rejected_before_any_dao_call(self) -> None:
        with self.assertRaises(ValidationError):
            make_employee(None, salary="-1")
        self.employee_dao.insert.assert_not_called()

    def test_duplicate_email_is_rejected(self) -> None:
        self.employee_dao.find_by_email.return_value = self.mid
        new = make_employee(None, manager_id=1)
        new.email = self.mid.email
        with self.assertRaises(ValidationError):
            self.service.add_employee(new)
        self.employee_dao.insert.assert_not_called()

    def test_delete_spanning_three_dao_calls_rolls_back_and_wraps_db_error(self) -> None:
        low_level = RuntimeError("deadlock victim")
        self.employee_dao.delete.side_effect = low_level
        with self.assertRaises(DataAccessError) as ctx:
            self.service.delete_employee(23)
        self.assertIs(ctx.exception.__cause__, low_level)          # original cause preserved
        self.employee_dao.clear_manager_for_reports.assert_called_once_with(23)
        self.review_dao.clear_reviewer.assert_called_once_with(23)
        self.connection.rollback.assert_called_once()
        self.connection.commit.assert_not_called()

    def test_successful_delete_commits_once(self) -> None:
        self.employee_dao.delete.return_value = True
        self.assertTrue(self.service.delete_employee(24))
        self.connection.commit.assert_called_once()

    def test_service_holds_class_level_connection(self) -> None:
        self.assertIs(EmployeeService.connection, self.connection)


if __name__ == "__main__":
    unittest.main()
