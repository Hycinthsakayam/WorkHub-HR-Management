"""MainModule - menu-driven console application for WorkHub.

Run from the project root:   python -m main.main_module
All exceptions raised by the service / entity layers are handled here; the
console never crashes on bad input.
"""

from __future__ import annotations

import sys
from collections.abc import Callable, Iterable, Sequence
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dao.concurrency_service import ConcurrencyService, TimedRun, build_dashboard_loaders  # noqa: E402
from dao.department_service import DepartmentService  # noqa: E402
from dao.employee_service import EmployeeService  # noqa: E402
from dao.interfaces import (  # noqa: E402
    IDepartmentService,
    IEmployeeService,
    ILeaveRequestService,
    IPerformanceReviewService,
    IPlantService,
    ITimesheetService,
)
from dao.leave_request_service import LeaveRequestService  # noqa: E402
from dao.performance_review_service import PerformanceReviewService  # noqa: E402
from dao.plant_service import PlantService  # noqa: E402
from dao.report_generator import ReportGenerator  # noqa: E402
from dao.timesheet_service import TimesheetService  # noqa: E402
from entity import (  # noqa: E402
    LEAVE_STATUSES,
    LEAVE_TYPES,
    Department,
    Employee,
    LeaveRequest,
    PerformanceReview,
    Plant,
    Timesheet,
)
from exception import (  # noqa: E402
    CircularReportingError,
    DataAccessError,
    DuplicateReviewError,
    EmployeeNotFoundError,
    InsufficientLeaveBalanceError,
    InvalidLeaveRequestError,
    InvalidTimesheetError,
    RecordNotFoundError,
    UnauthorizedApprovalError,
    ValidationError,
    WorkHubError,
)
from main.domain_demo import run_domain_demo  # noqa: E402
from util.db_connection import DBConnection  # noqa: E402


class _Cancelled(Exception):
    """User typed 'q' at a prompt - abandon the current operation."""


# ============================================================================
# Console input / output helpers (no business rules here)
# ============================================================================
def _prompt(label: str, default: object = None) -> str:
    suffix = f" [{default}]" if default not in (None, "") else ""
    raw = input(f"  {label}{suffix}: ").strip()
    if raw.lower() == "q":
        raise _Cancelled
    return raw


def read_text(label: str, default: str | None = None, required: bool = True) -> str | None:
    while True:
        raw = _prompt(label, default)
        if raw:
            return raw
        if default is not None:
            return default
        if not required:
            return None
        print("    A value is required (or 'q' to cancel).")


def read_int(label: str, default: int | None = None, required: bool = True) -> int | None:
    while True:
        raw = _prompt(label, default)
        if not raw:
            if default is not None or not required:
                return default
            print("    A number is required (or 'q' to cancel).")
            continue
        if raw.lower() in ("none", "null", "-"):
            if not required:
                return None
        try:
            return int(raw)
        except ValueError:
            print("    Please enter a whole number.")


def read_decimal(label: str, default: Decimal | None = None) -> Decimal:
    while True:
        raw = _prompt(label, default)
        if not raw and default is not None:
            return default
        try:
            return Decimal(raw)
        except InvalidOperation:
            print("    Please enter a number, e.g. 8 or 7.5.")


def read_date(label: str, default: date | None = None) -> date:
    while True:
        raw = _prompt(f"{label} (YYYY-MM-DD)", default)
        if not raw and default is not None:
            return default
        try:
            return date.fromisoformat(raw)
        except ValueError:
            print("    Please enter a date like 2026-11-19.")


def read_choice(label: str, options: Sequence[str], default: str | None = None) -> str:
    lookup = {o.lower(): o for o in options}
    while True:
        raw = _prompt(f"{label} ({'/'.join(options)})", default)
        if not raw and default is not None:
            return default
        if raw.lower() in lookup:
            return lookup[raw.lower()]
        print(f"    Choose one of: {', '.join(options)}.")


def print_table(headers: Sequence[str], rows: Iterable[Sequence[Any]]) -> None:
    rows = [["" if v is None else str(v) for v in row] for row in rows]
    if not rows:
        print("  (no records)")
        return
    widths = [max(len(h), *(len(r[i]) for r in rows)) for i, h in enumerate(headers)]
    line = "  " + "  ".join(h.ljust(w) for h, w in zip(headers, widths))
    print(line)
    print("  " + "  ".join("-" * w for w in widths))
    for row in rows:
        print("  " + "  ".join(v.ljust(w) for v, w in zip(row, widths)))
    print(f"  {len(rows)} record(s)")


def print_timed(run: TimedRun[Any]) -> None:
    print(f"  {run.label} with {run.workers} worker(s)")
    print(f"    started : {run.started:%Y-%m-%d %H:%M:%S.%f}")
    print(f"    finished: {run.finished:%Y-%m-%d %H:%M:%S.%f}")
    print(f"    elapsed : {run.elapsed_seconds:.3f} s")


def print_speedup(sequential: TimedRun[Any], concurrent: TimedRun[Any]) -> None:
    if concurrent.elapsed_seconds > 0:
        print(f"  => speed-up: {sequential.elapsed_seconds / concurrent.elapsed_seconds:.1f}x "
              f"({sequential.elapsed_seconds:.3f} s sequential vs {concurrent.elapsed_seconds:.3f} s concurrent)")


# ============================================================================
# MainModule
# ============================================================================
class MainModule:
    def __init__(self) -> None:
        # Program to the interfaces; the concrete classes are chosen only here.
        self.employee_service: IEmployeeService = EmployeeService()
        self.department_service: IDepartmentService = DepartmentService()
        self.plant_service: IPlantService = PlantService()
        self.leave_service: ILeaveRequestService = LeaveRequestService()
        self.timesheet_service: ITimesheetService = TimesheetService()
        self.review_service: IPerformanceReviewService = PerformanceReviewService()
        self.reports = ReportGenerator()
        self.concurrency = ConcurrencyService(max_workers=8, io_delay=0.05)

    # ------------------------------------------------------------- framework
    @staticmethod
    def _execute(action: Callable[[], None]) -> None:
        """Run one menu action and turn every exception into a clear console message."""
        try:
            action()
        except _Cancelled:
            print("  Cancelled.")
        except EmployeeNotFoundError as exc:
            print(f"  Not found: {exc}")
        except RecordNotFoundError as exc:
            print(f"  Not found: {exc}")
        except InsufficientLeaveBalanceError as exc:
            print(f"  Leave rejected - {exc}")
        except InvalidLeaveRequestError as exc:
            print(f"  Invalid leave request: {exc}")
        except InvalidTimesheetError as exc:
            print(f"  Invalid timesheet: {exc}")
        except UnauthorizedApprovalError as exc:
            print(f"  Authorization error: {exc}")
        except DuplicateReviewError as exc:
            print(f"  Duplicate review: {exc}")
        except CircularReportingError as exc:
            print(f"  Reporting hierarchy error: {exc}")
        except ValidationError as exc:
            print(f"  Validation error: {exc}")
        except DataAccessError as exc:
            print(f"  Database error: {exc}")
        except WorkHubError as exc:
            print(f"  Error: {exc}")
        except Exception as exc:  # noqa: BLE001 - last resort: the console must never crash
            print(f"  Unexpected error ({type(exc).__name__}): {exc}")

    def _submenu(self, title: str, items: Sequence[tuple[str, Callable[[], None]]]) -> None:
        while True:
            print(f"\n--- {title} ---")
            for number, (label, _) in enumerate(items, start=1):
                print(f"  {number}. {label}")
            print("  0. Back")
            choice = input("Select an option: ").strip()
            if choice == "0":
                return
            if choice.isdigit() and 1 <= int(choice) <= len(items):
                self._execute(items[int(choice) - 1][1])
            else:
                print("  Invalid option, try again.")

    def run(self) -> None:
        menu: list[tuple[str, str, Callable[[], None]]] = [
            ("1", "Employee operations", self.employee_menu),
            ("2", "Department operations", self.department_menu),
            ("3", "Plant operations", self.plant_menu),
            ("4", "Leave Request operations", self.leave_menu),
            ("5", "Timesheet operations", self.timesheet_menu),
            ("6", "Performance Review operations", self.review_menu),
            ("7", "Domain operations", self.domain_menu),
            ("8", "Reports", self.reports_menu),
            ("9", "Concurrency demo", self.concurrency_menu),
        ]
        print("=" * 60)
        print("  WorkHub - Employee and HR Management System")
        print("  Ferrovia Industrial Group   (type 'q' at any prompt to cancel)")
        print("=" * 60)
        try:
            while True:
                print("\n===== MAIN MENU =====")
                for key, label, _ in menu:
                    print(f"  {key}. {label}")
                print("  0. Exit")
                choice = input("Select an option: ").strip()
                if choice == "0":
                    print("Goodbye!")
                    return
                action = next((fn for key, _, fn in menu if key == choice), None)
                if action is None:
                    print("  Invalid option, try again.")
                else:
                    self._execute(action)
        except (KeyboardInterrupt, EOFError):
            print("\nExiting WorkHub.")
        finally:
            DBConnection.close_connection()

    # ========================================================== 1. Employee
    @staticmethod
    def _employee_rows(employees: Iterable[Employee]) -> list[list[Any]]:
        return [[e.employee_id, e.full_name, e.email, e.department_id, e.manager_id, e.hire_date,
                 f"{e.salary:,.2f}", e.role] for e in employees]

    _EMPLOYEE_HEADERS = ("ID", "Name", "Email", "Dept", "Mgr", "Hired", "Salary", "Role")

    def employee_menu(self) -> None:
        self._submenu("Employee operations", [
            ("Get employee by ID", self.get_employee),
            ("List all employees", self.list_employees),
            ("Add employee", self.add_employee),
            ("Update employee", self.update_employee),
            ("Delete employee", self.delete_employee),
        ])

    def get_employee(self) -> None:
        employee = self.employee_service.get_employee_by_id(read_int("Employee ID"))
        print_table(self._EMPLOYEE_HEADERS, self._employee_rows([employee]))

    def list_employees(self) -> None:
        print_table(self._EMPLOYEE_HEADERS, self._employee_rows(self.employee_service.get_all_employees()))

    def _fill_employee(self, employee: Employee, editing: bool) -> Employee:
        employee.first_name = read_text("First name", employee.first_name if editing else None)
        employee.last_name = read_text("Last name", employee.last_name if editing else None)
        employee.email = read_text("Email", employee.email if editing else None)
        employee.department_id = read_int("Department ID ('-' for none)", employee.department_id, required=False)
        employee.hire_date = read_date("Hire date", employee.hire_date if editing else date.today())
        employee.salary = read_decimal("Annual salary", employee.salary if editing else None)
        if not editing:
            employee.manager_id = read_int("Manager ID (blank for none)", None, required=False)
        return employee

    def add_employee(self) -> None:
        employee = self._fill_employee(Employee(), editing=False)
        new_id = self.employee_service.add_employee(employee)
        print(f"  Employee #{new_id} added.")

    def update_employee(self) -> None:
        employee = self.employee_service.get_employee_by_id(read_int("Employee ID to update"))
        print("  Press Enter to keep the current value.")
        self._fill_employee(employee, editing=True)
        employee.manager_id = read_int("Manager ID ('-' for none)", employee.manager_id, required=False)
        self.employee_service.update_employee(employee)
        print(f"  Employee #{employee.employee_id} updated.")

    def delete_employee(self) -> None:
        employee_id = read_int("Employee ID to delete")
        employee = self.employee_service.get_employee_by_id(employee_id)
        if read_choice(f"Delete {employee.full_name} and their leave/timesheet/review records?",
                       ["y", "n"], "n") == "y":
            self.employee_service.delete_employee(employee_id)
            print(f"  Employee #{employee_id} deleted.")

    # ======================================================== 2. Department
    def _department_rows(self, departments: Iterable[Department]) -> list[list[Any]]:
        return [[d.department_id, d.department_name, d.plant_id] for d in departments]

    def department_menu(self) -> None:
        self._submenu("Department operations", [
            ("Get department by ID", self.get_department),
            ("List all departments", self.list_departments),
            ("Add department", self.add_department),
            ("Update department", self.update_department),
            ("Delete department", self.delete_department),
        ])

    def get_department(self) -> None:
        department = self.department_service.get_department_by_id(read_int("Department ID"))
        print_table(("ID", "Name", "Plant"), self._department_rows([department]))

    def list_departments(self) -> None:
        print_table(("ID", "Name", "Plant"), self._department_rows(self.department_service.get_all_departments()))

    def add_department(self) -> None:
        department = Department()
        department.department_name = read_text("Department name")
        department.plant_id = read_int("Plant ID (blank for none)", None, required=False)
        print(f"  Department #{self.department_service.add_department(department)} added.")

    def update_department(self) -> None:
        department = self.department_service.get_department_by_id(read_int("Department ID to update"))
        department.department_name = read_text("Department name", department.department_name)
        department.plant_id = read_int("Plant ID ('-' for none)", department.plant_id, required=False)
        self.department_service.update_department(department)
        print(f"  Department #{department.department_id} updated.")

    def delete_department(self) -> None:
        department_id = read_int("Department ID to delete")
        self.department_service.delete_department(department_id)
        print(f"  Department #{department_id} deleted.")

    # ============================================================= 3. Plant
    def plant_menu(self) -> None:
        self._submenu("Plant operations", [
            ("Get plant by ID", self.get_plant),
            ("List all plants", self.list_plants),
            ("Add plant", self.add_plant),
            ("Update plant", self.update_plant),
            ("Delete plant", self.delete_plant),
        ])

    def get_plant(self) -> None:
        plant = self.plant_service.get_plant_by_id(read_int("Plant ID"))
        print_table(("ID", "Name", "City"), [[plant.plant_id, plant.plant_name, plant.city]])

    def list_plants(self) -> None:
        print_table(("ID", "Name", "City"),
                    [[p.plant_id, p.plant_name, p.city] for p in self.plant_service.get_all_plants()])

    def add_plant(self) -> None:
        plant = Plant()
        plant.plant_name = read_text("Plant name")
        plant.city = read_text("City")
        print(f"  Plant #{self.plant_service.add_plant(plant)} added.")

    def update_plant(self) -> None:
        plant = self.plant_service.get_plant_by_id(read_int("Plant ID to update"))
        plant.plant_name = read_text("Plant name", plant.plant_name)
        plant.city = read_text("City", plant.city)
        self.plant_service.update_plant(plant)
        print(f"  Plant #{plant.plant_id} updated.")

    def delete_plant(self) -> None:
        plant_id = read_int("Plant ID to delete")
        self.plant_service.delete_plant(plant_id)
        print(f"  Plant #{plant_id} deleted.")

    # ===================================================== 4. Leave Request
    _LEAVE_HEADERS = ("ID", "Employee", "Type", "Start", "End", "Days", "Status")

    @staticmethod
    def _leave_rows(requests: Iterable[LeaveRequest]) -> list[list[Any]]:
        return [[r.leave_id, r.employee_id, r.leave_type, r.start_date, r.end_date, r.calculate_days(), r.status]
                for r in requests]

    def leave_menu(self) -> None:
        self._submenu("Leave Request operations", [
            ("Get leave request by ID", self.get_leave),
            ("List all leave requests", self.list_leaves),
            ("Add leave request", self.add_leave),
            ("Update leave request", self.update_leave),
            ("Delete leave request", self.delete_leave),
        ])

    def get_leave(self) -> None:
        request = self.leave_service.get_leave_request_by_id(read_int("Leave ID"))
        print_table(self._LEAVE_HEADERS, self._leave_rows([request]))

    def list_leaves(self) -> None:
        print_table(self._LEAVE_HEADERS, self._leave_rows(self.leave_service.get_all_leave_requests()))

    def _read_new_leave(self) -> LeaveRequest:
        employee_id = read_int("Employee ID")
        leave_type = read_choice("Leave type", LEAVE_TYPES, "Annual")
        start = read_date("Start date")
        end = read_date("End date", start)
        return LeaveRequest(employee_id=employee_id, leave_type=leave_type, start_date=start, end_date=end)

    def add_leave(self) -> None:
        request = self._read_new_leave()
        new_id = self.leave_service.add_leave_request(request)
        print(f"  Leave request #{new_id} submitted ({request.calculate_days()} working day(s), Pending).")

    def update_leave(self) -> None:
        request = self.leave_service.get_leave_request_by_id(read_int("Leave ID to update"))
        request.leave_type = read_choice("Leave type", LEAVE_TYPES, request.leave_type)
        start = read_date("Start date", request.start_date)
        request.set_dates(start, read_date("End date", max(request.end_date, start)))
        request.status = read_choice("Status", LEAVE_STATUSES, request.status)
        self.leave_service.update_leave_request(request)
        print(f"  Leave request #{request.leave_id} updated.")

    def delete_leave(self) -> None:
        leave_id = read_int("Leave ID to delete")
        self.leave_service.delete_leave_request(leave_id)
        print(f"  Leave request #{leave_id} deleted.")

    # ========================================================= 5. Timesheet
    _TIMESHEET_HEADERS = ("ID", "Employee", "Date", "Hours", "Overtime")

    @staticmethod
    def _timesheet_rows(sheets: Iterable[Timesheet]) -> list[list[Any]]:
        return [[t.timesheet_id, t.employee_id, t.work_date, t.hours_worked, t.overtime_hours] for t in sheets]

    def timesheet_menu(self) -> None:
        self._submenu("Timesheet operations", [
            ("Get timesheet by ID", self.get_timesheet),
            ("List all timesheets (latest 50)", self.list_timesheets),
            ("Add timesheet", self.add_timesheet),
            ("Update timesheet", self.update_timesheet),
            ("Delete timesheet", self.delete_timesheet),
        ])

    def get_timesheet(self) -> None:
        sheet = self.timesheet_service.get_timesheet_by_id(read_int("Timesheet ID"))
        print_table(self._TIMESHEET_HEADERS, self._timesheet_rows([sheet]))

    def list_timesheets(self) -> None:
        sheets = self.timesheet_service.get_all_timesheets()
        print(f"  {len(sheets)} timesheets in total; showing the latest 50.")
        print_table(self._TIMESHEET_HEADERS, self._timesheet_rows(sheets[-50:]))

    def _read_timesheet(self) -> Timesheet:
        employee_id = read_int("Employee ID")
        work_date = read_date("Work date", date.today())
        hours = read_decimal("Hours worked")
        overtime = read_decimal("Overtime hours", Decimal("0"))
        return Timesheet(employee_id=employee_id, work_date=work_date, hours_worked=hours, overtime_hours=overtime)

    def add_timesheet(self) -> None:
        sheet = self._read_timesheet()
        print(f"  Timesheet #{self.timesheet_service.add_timesheet(sheet)} recorded.")

    def update_timesheet(self) -> None:
        sheet = self.timesheet_service.get_timesheet_by_id(read_int("Timesheet ID to update"))
        sheet.work_date = read_date("Work date", sheet.work_date)
        sheet.hours_worked = read_decimal("Hours worked", sheet.hours_worked)
        sheet.overtime_hours = read_decimal("Overtime hours", sheet.overtime_hours)
        self.timesheet_service.update_timesheet(sheet)
        print(f"  Timesheet #{sheet.timesheet_id} updated.")

    def delete_timesheet(self) -> None:
        timesheet_id = read_int("Timesheet ID to delete")
        self.timesheet_service.delete_timesheet(timesheet_id)
        print(f"  Timesheet #{timesheet_id} deleted.")

    # ================================================ 6. Performance Review
    _REVIEW_HEADERS = ("ID", "Employee", "Reviewer", "Date", "Rating", "Comments")

    @staticmethod
    def _review_rows(reviews: Iterable[PerformanceReview]) -> list[list[Any]]:
        return [[r.review_id, r.employee_id, r.reviewer_id, r.review_date, r.rating, r.comments[:45]]
                for r in reviews]

    def review_menu(self) -> None:
        self._submenu("Performance Review operations", [
            ("Get performance review by ID", self.get_review),
            ("List all performance reviews", self.list_reviews),
            ("Add performance review", self.add_review),
            ("Update performance review", self.update_review),
            ("Delete performance review", self.delete_review),
        ])

    def get_review(self) -> None:
        review = self.review_service.get_performance_review_by_id(read_int("Review ID"))
        print_table(self._REVIEW_HEADERS, self._review_rows([review]))

    def list_reviews(self) -> None:
        print_table(self._REVIEW_HEADERS, self._review_rows(self.review_service.get_all_performance_reviews()))

    def add_review(self) -> None:
        review = PerformanceReview(
            employee_id=read_int("Employee ID"),
            reviewer_id=read_int("Reviewer ID (blank for none)", None, required=False),
            review_date=read_date("Review date", date.today()),
            rating=read_int("Rating (1-5)"),
            comments=read_text("Comments", "", required=False) or "",
        )
        print(f"  Performance review #{self.review_service.add_performance_review(review)} submitted.")

    def update_review(self) -> None:
        review = self.review_service.get_performance_review_by_id(read_int("Review ID to update"))
        review.review_date = read_date("Review date", review.review_date)
        review.rating = read_int("Rating (1-5)", review.rating)
        review.comments = read_text("Comments", review.comments, required=False) or ""
        self.review_service.update_performance_review(review)
        print(f"  Performance review #{review.review_id} updated.")

    def delete_review(self) -> None:
        review_id = read_int("Review ID to delete")
        self.review_service.delete_performance_review(review_id)
        print(f"  Performance review #{review_id} deleted.")

    # ================================================= 7. Domain operations
    def domain_menu(self) -> None:
        self._submenu("Domain operations", [
            ("Request leave (Employee.request_leave)", self.request_leave),
            ("Leave history for an employee", self.leave_history),
            ("Approve leave (Manager.approve_leave)", self.approve_leave),
            ("Reject leave (Manager.reject_leave)", self.reject_leave),
            ("Check leave balance", self.leave_balance),
            ("Submit timesheet (Timesheet.validate_hours)", self.add_timesheet),
            ("Calculate monthly payroll (PayrollRecord.calculate_net_pay)", self.payroll_for_employee),
            ("Conduct performance review (Manager.conduct_review)", self.conduct_review),
            ("Assign manager (reporting-cycle check)", self.assign_manager),
            ("Direct reports & reporting chain (get_direct_reports)", self.show_hierarchy),
            ("Department headcount (Department.headcount)", self.department_headcount),
            ("Review cycle completion rate", self.review_completion),
            ("Domain model demo - polymorphism & rule violations (no DB)", run_domain_demo),
        ])

    def request_leave(self) -> None:
        request = self._read_new_leave()
        new_id = self.leave_service.request_leave(request)
        print(f"  Leave request #{new_id} submitted ({request.calculate_days()} working day(s), Pending).")

    def leave_history(self) -> None:
        employee_id = read_int("Employee ID")
        print_table(self._LEAVE_HEADERS,
                    self._leave_rows(self.leave_service.get_leave_requests_for_employee(employee_id)))

    def review_completion(self) -> None:
        year = read_int("Review cycle year", date.today().year)
        rate = self.review_service.get_review_completion_rate(year)
        print(f"  {rate:.2f}% of employees have a {year} performance review.")

    def approve_leave(self) -> None:
        leave_id = read_int("Leave ID")
        approver_id = read_int("Your employee ID (approver)")
        remaining = self.leave_service.approve_leave(leave_id, approver_id)
        balance = "unlimited" if remaining is None else f"{remaining} day(s)"
        print(f"  Leave request #{leave_id} approved. Remaining balance for that type: {balance}.")

    def reject_leave(self) -> None:
        leave_id = read_int("Leave ID")
        request = self.leave_service.reject_leave(leave_id, read_int("Your employee ID (approver)"))
        print(f"  Leave request #{request.leave_id} rejected.")

    def leave_balance(self) -> None:
        employee_id = read_int("Employee ID")
        year = read_int("Year", date.today().year)
        employee = self.employee_service.get_employee_by_id(employee_id)
        rows = []
        for leave_type in LEAVE_TYPES:
            remaining = self.leave_service.get_leave_balance(employee_id, leave_type, year)
            entitlement = employee.leave_entitlement(leave_type)
            rows.append([leave_type, "unlimited" if entitlement is None else entitlement,
                         "unlimited" if remaining is None else remaining])
        print(f"  {employee.full_name} ({employee.role}) - {year}")
        print_table(("Leave type", "Entitlement", "Remaining"), rows)

    def payroll_for_employee(self) -> None:
        last_month = date.today().replace(day=1) - timedelta(days=1)
        employee_id = read_int("Employee ID")
        year = read_int("Year", last_month.year)
        month = read_int("Month (1-12)", last_month.month)
        record = self.timesheet_service.calculate_payroll(employee_id, year, month)
        print(f"  Payroll {record.period} for {record.employee.full_name} ({record.employee.role})")
        print(f"    Overtime hours : {record.overtime_hours}")
        print(f"    Gross pay      : {record.gross_pay}")
        print(f"    Deductions     : {record.deductions}  (12% PF on base + 10% tax on gross)")
        print(f"    Net pay        : {record.calculate_net_pay()}")

    def conduct_review(self) -> None:
        manager = self.employee_service.get_manager(read_int("Reviewer (manager) employee ID"))
        employee = self.employee_service.get_employee_by_id(read_int("Employee ID to review"))
        review = manager.conduct_review(employee, read_int("Rating (1-5)"),
                                        read_text("Comments", "", required=False) or "",
                                        read_date("Review date", date.today()))
        print(f"  Review #{self.review_service.submit(review)} submitted by {manager.full_name}.")

    def assign_manager(self) -> None:
        employee_id = read_int("Employee ID")
        manager_id = read_int("New manager ID ('-' for none)", None, required=False)
        employee = self.employee_service.assign_manager(employee_id, manager_id)
        print(f"  {employee.full_name} now reports to #{employee.manager_id}.")

    def show_hierarchy(self) -> None:
        employee_id = read_int("Employee ID")
        manager = self.employee_service.get_manager(employee_id)
        chain = self.employee_service.get_reporting_chain(employee_id)
        path = " -> ".join([manager.full_name] + [m.full_name for m in chain])
        print(f"  Reporting chain: {path}")
        print("  Direct reports:")
        print_table(self._EMPLOYEE_HEADERS, self._employee_rows(manager.get_direct_reports()))

    def department_headcount(self) -> None:
        department = self.department_service.get_department_with_employees(read_int("Department ID"))
        plant = department.plant.plant_name if department.plant else "-"
        db_count = self.department_service.get_headcount(department.department_id)
        print(f"  {department.department_name} @ {plant}: headcount {department.headcount()} "
              f"(database count: {db_count})")
        print_table(self._EMPLOYEE_HEADERS, self._employee_rows(department.employees))

    # =========================================================== 8. Reports
    def reports_menu(self) -> None:
        self._submenu("Reports", [
            ("Departments by headcount", self.report_headcount),
            ("Employees on leave today", self.report_on_leave_today),
            ("Average overtime by department", self.report_overtime),
            ("Top-rated employees", self.report_top_rated),
            ("Pending leave approvals for a manager", self.report_pending_approvals),
            ("Salary distribution by department", self.report_salary_distribution),
        ])

    def _department_names(self) -> dict[int, str]:
        return {d.department_id: d.department_name for d in self.department_service.get_all_departments()}

    def _employee_names(self) -> dict[int, str]:
        return {e.employee_id: e.full_name for e in self.employee_service.get_all_employees()}

    def report_headcount(self) -> None:
        names = self._department_names()
        result = self.reports.get_departments_by_headcount(self.employee_service.get_all_employees())
        print_table(("Dept", "Department", "Headcount"),
                    [[d, names.get(d, "(none)"), n] for d, n in result])

    def report_on_leave_today(self) -> None:
        today = date.today()
        names = self._employee_names()
        result = self.reports.get_employees_on_leave_today(self.leave_service.get_all_leave_requests(), today)
        print(f"  On leave today ({today}):")
        print_table(("Leave", "Employee", "Name", "Type", "Start", "End"),
                    [[r.leave_id, r.employee_id, names.get(r.employee_id, "?"), r.leave_type,
                      r.start_date, r.end_date] for r in result])

    def report_overtime(self) -> None:
        last_month_end = date.today().replace(day=1) - timedelta(days=1)
        start = read_date("From", last_month_end.replace(day=1))
        end = read_date("To", last_month_end)
        employees = self.employee_service.get_all_employees()
        lookup = {e.employee_id: e.department_id for e in employees}
        names = self._department_names()
        result = self.reports.get_average_overtime_by_department(
            self.timesheet_service.get_timesheets_for_period(start, end), lookup)
        print_table(("Dept", "Department", "Avg overtime h/day"),
                    [[d, names.get(d, "(none)"), avg] for d, avg in result.items()])

    def report_top_rated(self) -> None:
        top_n = read_int("How many employees", 5)
        names = self._employee_names()
        result = self.reports.get_top_rated_employees(self.review_service.get_all_performance_reviews(), top_n)
        print_table(("Rank", "Employee", "Name", "Avg rating"),
                    [[i, e, names.get(e, "?"), avg] for i, (e, avg) in enumerate(result, start=1)])

    def report_pending_approvals(self) -> None:
        manager = self.employee_service.get_manager(read_int("Manager employee ID"))
        result = self.reports.get_pending_leave_approvals(self.leave_service.get_all_leave_requests(), manager)
        print(f"  Pending approvals for {manager.full_name}:")
        print_table(self._LEAVE_HEADERS, self._leave_rows(result))

    def report_salary_distribution(self) -> None:
        names = self._department_names()
        result = self.reports.get_salary_distribution_by_department(self.employee_service.get_all_employees())
        print_table(("Dept", "Department", "Count", "Min", "Max", "Average"),
                    [[d, names.get(d, "(none)"), s.count, f"{s.minimum:,.2f}", f"{s.maximum:,.2f}",
                      f"{s.average:,.2f}"] for d, s in result.items()])

    # ================================================= 9. Concurrency demo
    def concurrency_menu(self) -> None:
        self._submenu("Concurrency demo (worker pool / futures)", [
            ("Parallel monthly payroll calculation", self.demo_payroll),
            ("Bulk leave balance recalculation", self.demo_leave_recalculation),
            ("Review cycle reminder sweep", self.demo_review_reminders),
            ("HR dashboard load", self.demo_dashboard),
            ("Run all four scenarios", self.demo_all),
        ])

    def demo_payroll(self, interactive: bool = True) -> None:
        last_month = date.today().replace(day=1) - timedelta(days=1)
        year = read_int("Year", last_month.year) if interactive else last_month.year
        month = read_int("Month (1-12)", last_month.month) if interactive else last_month.month
        start = date(year, month, 1)
        end = (start.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
        employees = self.employee_service.get_all_employees()
        timesheets = self.timesheet_service.get_timesheets_for_period(start, end)
        print(f"\n  Payroll run {year}-{month:02d}: {len(employees)} employees, {len(timesheets)} timesheets")
        sequential = self.concurrency.run_payroll(employees, timesheets, year, month, sequential=True)
        print_timed(sequential)
        concurrent = self.concurrency.run_payroll(employees, timesheets, year, month)
        print_timed(concurrent)
        print_speedup(sequential, concurrent)
        report = concurrent.result
        print_table(("Emp", "Name", "OT h", "Gross", "Deductions", "Net"),
                    [[r.employee_id, r.employee.full_name, r.overtime_hours, r.gross_pay.amount,
                      r.deductions.amount, r.net_pay.amount] for r in report.records])
        print(f"  TOTAL gross {report.total_gross} | deductions {report.total_deductions} | net {report.total_net}")
        for failure in report.failures:
            print(f"  FAILED {failure}")

    def demo_leave_recalculation(self, interactive: bool = True) -> None:
        department_id = read_int("Department ID", 3) if interactive else 3
        fiscal_year = read_int("New fiscal year", date.today().year + 1) if interactive else date.today().year + 1
        department = self.department_service.get_department_with_employees(department_id)
        requests = self.leave_service.get_all_leave_requests()
        print(f"\n  Opening {fiscal_year} balances for {department.department_name} "
              f"({department.headcount()} employees)")
        sequential = self.concurrency.recalculate_leave_balances(department.employees, requests, fiscal_year,
                                                                 sequential=True)
        print_timed(sequential)
        concurrent = self.concurrency.recalculate_leave_balances(department.employees, requests, fiscal_year)
        print_timed(concurrent)
        print_speedup(sequential, concurrent)
        print_table(("Emp", "Name", *LEAVE_TYPES),
                    [[r.employee_id, r.employee_name,
                      *("unlimited" if r.balances[t] is None else r.balances[t] for t in LEAVE_TYPES)]
                     for r in concurrent.result])

    def demo_review_reminders(self, interactive: bool = True) -> None:
        cycle = read_int("Review cycle year", date.today().year) if interactive else date.today().year
        employees = self.employee_service.get_all_employees()
        reviews = self.review_service.get_all_performance_reviews()
        print(f"\n  Scanning {len(employees)} employees for missing {cycle} reviews")
        sequential = self.concurrency.review_reminder_sweep(employees, reviews, cycle, sequential=True)
        print_timed(sequential)
        concurrent = self.concurrency.review_reminder_sweep(employees, reviews, cycle)
        print_timed(concurrent)
        print_speedup(sequential, concurrent)
        print(f"  {len(concurrent.result)} reminder(s) queued:")
        for reminder in concurrent.result:
            print(f"    - {reminder.message}")

    def demo_dashboard(self, interactive: bool = True) -> None:  # noqa: ARG002
        loaders = build_dashboard_loaders(DBConnection.open_new_connection)
        print("\n  Loading HR dashboard tiles (each query on its own connection)")
        sequential = self.concurrency.load_dashboard(loaders, sequential=True)
        print_timed(sequential)
        concurrent = self.concurrency.load_dashboard(loaders)
        print_timed(concurrent)
        print_speedup(sequential, concurrent)
        print("  +--------------------------- HR DASHBOARD ---------------------------+")
        for name, value in concurrent.result.items():
            print(f"  | {name:<24}: {value}")
        print("  +--------------------------------------------------------------------+")

    def demo_all(self) -> None:
        for scenario in (self.demo_payroll, self.demo_leave_recalculation,
                         self.demo_review_reminders, self.demo_dashboard):
            self._execute(lambda s=scenario: s(interactive=False))


def main() -> None:
    try:
        app = MainModule()
    except WorkHubError as exc:
        print(f"WorkHub could not start: {exc}")
        print("Check config.ini and that SQL Server is running (see README.md).")
        sys.exit(1)
    app.run()


if __name__ == "__main__":
    main()
