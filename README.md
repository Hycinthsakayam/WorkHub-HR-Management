# WorkHub – Employee and HR Management System

Incremental capstone project for the Hexaware training

WorkHub is a console app for a manufacturing company that still handles employee records, leave,
timesheets, payroll inputs and performance reviews on paper and in Excel. It keeps everything in a
SQL Server database and runs from a simple menu in the terminal.

Built with Python, SQL Server (SSMS), pyodbc and unittest.

## What it does

- Add, view, update and delete employees, departments, plants, leave requests, timesheets and reviews
- Leave requests with a proper balance per leave type. Only the employee's own manager can approve them.
- Monthly payroll worked out from timesheets (base pay, overtime, deductions, net pay)
- Performance reviews, one per employee per year
- Reporting hierarchy, with a check so nobody ends up being their own manager
- Six reports, for example who's on leave today, salary by department and top-rated employees
- A concurrency demo: payroll for every employee calculated in parallel, with before/after timestamps

## How I built it (sprint by sprint)

**Sprint 1 – Database.** I designed `WorkHubDB` with six tables, keys, constraints and sample data
(30 employees, 1,710 timesheet rows), and wrote a script that tests every constraint. I also added
views, stored procedures, triggers, a cursor job for payroll and a small MongoDB part.

**Sprint 2 – OOP.** I made the entity classes (Employee, Manager, Department, Plant, LeaveRequest,
Timesheet, PerformanceReview, PayrollRecord). Manager extends Employee, and the business rules live
inside the classes. `main/domain_demo.py` shows them working without a database.

**Sprint 3 – Advanced Python.** I wrote the service interfaces (abstract base classes) with all 30
CRUD methods, the 7 custom exceptions, the ReportGenerator and the four concurrency scenarios.

**Sprint 4 – Connecting it all.** This sprint added `config.ini`, PropertyUtil and DBConnection, plus
the SQL Server code for every service method, always with parameterised queries. It also added the
menu-driven `MainModule` and 56 unit tests that use mocks, so they don't need a database.

## Project layout

```
entity/      classes for each table (+ Manager, PayrollRecord)
dao/         service interfaces, services, SQL Server DAOs, reports, concurrency
exception/   custom exceptions
util/        PropertyUtil and DBConnection
main/        MainModule (the menu) and the domain demo
tests/       unit tests
sql/         database scripts, numbered in run order
mongodb/     MongoDB scripts
docs/        ER diagram
```

