"""FastAPI routes for Explainable Interview Reports, HR Override, and Analytics."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import CurrentUser, Role, require_roles
from app.modules.reports.schemas import (
    AnalyticsSummaryResponse,
    InterviewReportResponse,
    ReportOverrideRequest,
)
from app.modules.reports.service import ReportService

router = APIRouter(prefix="/api/v1/reports", tags=["Reports & Analytics"])
service = ReportService()


@router.get("/analytics/summary", response_model=AnalyticsSummaryResponse)
async def get_analytics_summary(
    current_user: CurrentUser = Depends(
        require_roles(Role.COMPANY_ADMIN, Role.RECRUITER, Role.PLATFORM_ADMIN)
    ),
    db: AsyncSession = Depends(get_db),
) -> AnalyticsSummaryResponse:
    return await service.get_analytics(db, current_user.company_id)


@router.get("", response_model=list[InterviewReportResponse])
async def list_reports(
    current_user: CurrentUser = Depends(
        require_roles(Role.COMPANY_ADMIN, Role.RECRUITER, Role.PLATFORM_ADMIN)
    ),
    db: AsyncSession = Depends(get_db),
) -> list[InterviewReportResponse]:
    return await service.list_reports(db, current_user.company_id)


@router.post(
    "/interviews/{interview_id}/generate",
    response_model=InterviewReportResponse,
    status_code=status.HTTP_201_CREATED,
)
async def generate_report(
    interview_id: str,
    current_user: CurrentUser = Depends(
        require_roles(Role.COMPANY_ADMIN, Role.RECRUITER, Role.PLATFORM_ADMIN)
    ),
    db: AsyncSession = Depends(get_db),
) -> InterviewReportResponse:
    return await service.generate_report_for_interview(db, current_user, interview_id)


@router.patch("/{report_id}/override", response_model=InterviewReportResponse)
async def override_report(
    report_id: str,
    payload: ReportOverrideRequest,
    current_user: CurrentUser = Depends(
        require_roles(Role.COMPANY_ADMIN, Role.RECRUITER, Role.PLATFORM_ADMIN)
    ),
    db: AsyncSession = Depends(get_db),
) -> InterviewReportResponse:
    return await service.override_report(db, current_user, report_id, payload)
