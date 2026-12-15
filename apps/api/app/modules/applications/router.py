"""FastAPI routes for Applications and RAG-grounded AI Resume Screening."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import CurrentUser, Role, get_current_user, require_roles
from app.modules.applications.schemas import (
    ApplicationCreateRequest,
    ApplicationResponse,
    ApplicationStageUpdateRequest,
    ScreeningResultResponse,
)
from app.modules.applications.service import ApplicationService

router = APIRouter(prefix="/api/v1/applications", tags=["Applications & Screening"])
service = ApplicationService()


@router.post("", response_model=ApplicationResponse, status_code=status.HTTP_201_CREATED)
async def create_application(
    payload: ApplicationCreateRequest,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ApplicationResponse:
    return await service.create_application(db, current_user, payload)


@router.get("", response_model=list[ApplicationResponse])
async def list_applications(
    job_id: str | None = Query(default=None),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[ApplicationResponse]:
    return await service.list_applications(db, current_user, job_id=job_id)


@router.patch("/{application_id}/stage", response_model=ApplicationResponse)
async def update_application_stage(
    application_id: str,
    payload: ApplicationStageUpdateRequest,
    current_user: CurrentUser = Depends(
        require_roles(Role.COMPANY_ADMIN, Role.RECRUITER, Role.PLATFORM_ADMIN)
    ),
    db: AsyncSession = Depends(get_db),
) -> ApplicationResponse:
    return await service.update_stage(db, current_user, application_id, payload)


@router.post("/{application_id}/screen", response_model=ScreeningResultResponse)
async def screen_application(
    application_id: str,
    current_user: CurrentUser = Depends(
        require_roles(Role.COMPANY_ADMIN, Role.RECRUITER, Role.PLATFORM_ADMIN)
    ),
    db: AsyncSession = Depends(get_db),
) -> ScreeningResultResponse:
    return await service.run_ai_screening(db, current_user, application_id)
