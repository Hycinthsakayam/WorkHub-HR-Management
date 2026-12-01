"""Concurrency scenarios (Section 4.6) using a worker pool, tasks and futures.

All four scenarios run independent, I/O-bound tasks on a
``concurrent.futures.ThreadPoolExecutor`` and record before / after timestamps.
Running the same scenario with ``max_workers=1`` gives the sequential baseline,
so the speed-up can be measured.

* Payroll and reminder tasks include a short ``io_delay`` that stands in for the
  external call each task would make in production (posting to the payroll
  gateway / the notification queue).
* The HR dashboard runs *real* database queries concurrently; each loader opens
  its own connection, because a pyodbc connection must not be shared by
  threads executing statements at the same time.
"""

from __future__ import annotations

import queue
import time
from collections import defaultdict
from collections.abc import Callable, Iterable, Mapping
from concurrent.futures import Future, ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any, Generic, TypeVar

from dao.leave_request_service import LeaveRequestService
from dao.payroll_calculator import PayrollCalculator
from entity import LEAVE_TYPES, Employee, LeaveRequest, Money, PayrollRecord, PerformanceReview, Timesheet

R = TypeVar("R")

MAX_ANNUAL_CARRY_FORWARD = 5


@dataclass(frozen=True, slots=True)
class TimedRun(Generic[R]):
    """Result of one scenario run with its before / after timestamps."""

    label: str
    workers: int
    started: datetime
    finished: datetime
    result: R

    @property
    def elapsed_seconds(self) -> float:
        return (self.finished - self.started).total_seconds()


@dataclass(frozen=True, slots=True)
class PayrollRunReport:
    period: str
    records: tuple[PayrollRecord, ...]
    total_gross: Money
    total_deductions: Money
    total_net: Money
    failures: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ReviewReminder:
    employee_id: int
    employee_name: str
    manager_id: int | None
    message: str


@dataclass(slots=True)
class LeaveBalanceResult:
    employee_id: int
    employee_name: str
    balances: dict[str, int | None] = field(default_factory=dict)


class ConcurrencyService:
    def __init__(self, max_workers: int = 8, io_delay: float = 0.05) -> None:
        self._max_workers = max(1, max_workers)
        self._io_delay = max(0.0, io_delay)

    # ----------------------------------------------------------------- core
    def _timed(self, label: str, workers: int, work: Callable[[ThreadPoolExecutor], R]) -> TimedRun[R]:
        started = datetime.now()
        with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="workhub") as pool:
            result = work(pool)
        return TimedRun(label, workers, started, datetime.now(), result)

    def _workers(self, sequential: bool) -> int:
        return 1 if sequential else self._max_workers

    def _simulate_io(self) -> None:
        if self._io_delay:
            time.sleep(self._io_delay)

    # ------------------------------------------- 1. parallel monthly payroll
    def run_payroll(self, employees: Iterable[Employee], timesheets: Iterable[Timesheet],
                    year: int, month: int, sequential: bool = False) -> TimedRun[PayrollRunReport]:
        employees = list(employees)
        by_employee: dict[int, list[Timesheet]] = defaultdict(list)
        for sheet in timesheets:
            by_employee[sheet.employee_id].append(sheet)

        def task(employee: Employee) -> PayrollRecord:
            record = PayrollCalculator.calculate(employee, by_employee.get(employee.employee_id, []), year, month)
            self._simulate_io()                       # e.g. post payroll input to the payroll gateway
            return record

        def work(pool: ThreadPoolExecutor) -> PayrollRunReport:
            futures: dict[Future[PayrollRecord], Employee] = {pool.submit(task, e): e for e in employees}
            records: list[PayrollRecord] = []
            failures: list[str] = []
            for future in as_completed(futures):
                try:
                    records.append(future.result())
                except Exception as exc:  # noqa: BLE001 - one bad employee must not stop the run
                    failures.append(f"#{futures[future].employee_id}: {exc}")
            records.sort(key=lambda r: r.employee_id or 0)
            zero = Money.zero()
            return PayrollRunReport(
                period=f"{year}-{month:02d}",
                records=tuple(records),
                total_gross=sum((r.gross_pay for r in records), zero),
                total_deductions=sum((r.deductions for r in records), zero),
                total_net=sum((r.net_pay for r in records), zero),
                failures=tuple(failures),
            )

        return self._timed("Parallel monthly payroll", self._workers(sequential), work)

    # --------------------------------------- 2. bulk leave balance recalculation
    def recalculate_leave_balances(self, employees: Iterable[Employee], leave_requests: Iterable[LeaveRequest],
                                   fiscal_year: int, sequential: bool = False) -> TimedRun[list[LeaveBalanceResult]]:
        """Opening balances for ``fiscal_year``: entitlement, plus up to 5 unused Annual days carried forward."""
        employees = list(employees)
        history: dict[int, list[LeaveRequest]] = defaultdict(list)
        for request in leave_requests:
            history[request.employee_id].append(request)

        def task(employee: Employee) -> LeaveBalanceResult:
            requests = history.get(employee.employee_id, [])
            result = LeaveBalanceResult(employee.employee_id, employee.full_name)
            for leave_type in LEAVE_TYPES:
                opening = employee.leave_entitlement(leave_type)
                if opening is not None and leave_type == "Annual":
                    unused = LeaveRequestService.remaining_balance(employee, requests, leave_type, fiscal_year - 1)
                    opening += min(max(unused or 0, 0), MAX_ANNUAL_CARRY_FORWARD)
                result.balances[leave_type] = opening
            self._simulate_io()                       # e.g. write the new balance to the HR ledger
            return result

        def work(pool: ThreadPoolExecutor) -> list[LeaveBalanceResult]:
            futures = [pool.submit(task, e) for e in employees]
            return sorted((f.result() for f in futures), key=lambda r: r.employee_id)

        return self._timed("Bulk leave balance recalculation", self._workers(sequential), work)

    # ---------------------------------------------- 3. review reminder sweep
    def review_reminder_sweep(self, employees: Iterable[Employee], reviews: Iterable[PerformanceReview],
                              cycle_year: int, sequential: bool = False
                              ) -> TimedRun[list[ReviewReminder]]:
        """Find employees without a review in ``cycle_year`` and queue a reminder to their manager."""
        employees = list(employees)
        reviewed = {r.employee_id for r in reviews if r.review_cycle == cycle_year}
        outbox: "queue.Queue[ReviewReminder]" = queue.Queue()      # thread-safe notification queue

        def task(employee: Employee) -> None:
            if employee.employee_id in reviewed:
                return
            target = f"manager #{employee.manager_id}" if employee.manager_id else "HR"
            outbox.put(ReviewReminder(
                employee.employee_id, employee.full_name, employee.manager_id,
                f"Reminder to {target}: {employee.full_name} (#{employee.employee_id}) "
                f"has no {cycle_year} performance review.",
            ))
            self._simulate_io()                       # e.g. send the notification

        def work(pool: ThreadPoolExecutor) -> list[ReviewReminder]:
            for future in [pool.submit(task, e) for e in employees]:
                future.result()
            reminders: list[ReviewReminder] = []
            while not outbox.empty():
                reminders.append(outbox.get_nowait())
            return sorted(reminders, key=lambda r: r.employee_id)

        return self._timed("Review cycle reminder sweep", self._workers(sequential), work)

    # --------------------------------------------------- 4. HR dashboard load
    def load_dashboard(self, loaders: Mapping[str, Callable[[], Any]],
                       sequential: bool = False) -> TimedRun[dict[str, Any]]:
        """Run each dashboard loader as its own future; a failing tile shows its error."""

        def work(pool: ThreadPoolExecutor) -> dict[str, Any]:
            futures = {name: pool.submit(loader) for name, loader in loaders.items()}
            tiles: dict[str, Any] = {}
            for name, future in futures.items():
                try:
                    tiles[name] = future.result()
                except Exception as exc:  # noqa: BLE001
                    tiles[name] = f"unavailable ({exc})"
            return tiles

        return self._timed("HR dashboard load", self._workers(sequential), work)


def build_dashboard_loaders(connection_factory: Callable[[], Any], today: date | None = None
                            ) -> dict[str, Callable[[], Any]]:
    """Dashboard tiles that each query SQL Server on their own connection."""
    from dao.database_context import DatabaseContext
    from dao.sql import EmployeeDao, LeaveRequestDao, PerformanceReviewDao, TimesheetDao

    today = today or date.today()
    last_month_end = today.replace(day=1) - timedelta(days=1)
    last_month_start = last_month_end.replace(day=1)

    def with_connection(query: Callable[[DatabaseContext], Any]) -> Callable[[], Any]:
        def run() -> Any:
            connection = connection_factory()
            try:
                return query(DatabaseContext(connection))
            finally:
                connection.close()
        return run

    def headcount(db: DatabaseContext) -> int:
        return len(EmployeeDao(db).find_all())

    def pending_leave(db: DatabaseContext) -> int:
        return len(LeaveRequestDao(db).find_by_status("Pending"))

    def review_completion(db: DatabaseContext) -> str:
        total = len(EmployeeDao(db).find_all())
        reviewed = {r.employee_id for r in PerformanceReviewDao(db).find_by_cycle(today.year)}
        pct = 100.0 * len(reviewed) / total if total else 0.0
        return f"{pct:.1f}% ({len(reviewed)}/{total}) for {today.year}"

    def payroll_status(db: DatabaseContext) -> str:
        sheets = TimesheetDao(db).find_by_period(last_month_start, last_month_end)
        staff = len({s.employee_id for s in sheets})
        overtime = sum((s.overtime_hours for s in sheets), Decimal("0"))
        total = len(EmployeeDao(db).find_all())
        return (f"{last_month_start:%Y-%m}: timesheets from {staff}/{total} employees, "
                f"{overtime} overtime hours - {'READY' if total and staff == total else 'INCOMPLETE'}")

    return {
        "Headcount": with_connection(headcount),
        "Pending leave": with_connection(pending_leave),
        "Review completion rate": with_connection(review_completion),
        "Payroll status": with_connection(payroll_status),
    }
