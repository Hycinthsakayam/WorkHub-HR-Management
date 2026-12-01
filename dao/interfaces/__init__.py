"""Service interfaces (abc.ABC) and DAO contracts."""

from dao.interfaces.dao_contracts import (
    ICrudDao,
    IDepartmentDao,
    IEmployeeDao,
    ILeaveRequestDao,
    IPerformanceReviewDao,
    IPlantDao,
    ITimesheetDao,
)
from dao.interfaces.i_department_service import IDepartmentService
from dao.interfaces.i_employee_service import IEmployeeService
from dao.interfaces.i_leave_request_service import ILeaveRequestService
from dao.interfaces.i_performance_review_service import IPerformanceReviewService
from dao.interfaces.i_plant_service import IPlantService
from dao.interfaces.i_timesheet_service import ITimesheetService

__all__ = [
    "IEmployeeService", "IDepartmentService", "IPlantService", "ILeaveRequestService",
    "ITimesheetService", "IPerformanceReviewService",
    "ICrudDao", "IEmployeeDao", "IDepartmentDao", "IPlantDao", "ILeaveRequestDao",
    "ITimesheetDao", "IPerformanceReviewDao",
]
