"""FastAPI routes for Jobs and Question Bank."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import CurrentUser, Role, get_current_user, require_roles
from app.modules.jobs.schemas import (
    JobCreateRequest,
    JobResponse,
    JobUpdateRequest,
    QuestionBankCreateRequest,
    QuestionBankResponse,
)
from app.modules.jobs.service import JobService

router = APIRouter(prefix="/api/v1/jobs", tags=["Jobs & Question Bank"])
service = JobService()


@router.post("", response_model=JobResponse, status_code=status.HTTP_201_CREATED)
async def create_job(
    payload: JobCreateRequest,
    current_user: CurrentUser = Depends(
        require_roles(Role.COMPANY_ADMIN, Role.RECRUITER, Role.PLATFORM_ADMIN)
    ),
    db: AsyncSession = Depends(get_db),
) -> JobResponse:
    return await service.create_job(db, current_user, payload)


@router.get("", response_model=list[JobResponse])
async def list_jobs(
    status_filter: str | None = Query(default=None, alias="status"),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[JobResponse]:
    return await service.list_jobs(db, current_user.company_id, status_filter=status_filter)


@router.get("/question-bank", response_model=list[QuestionBankResponse])
async def list_question_bank(
    skill: str | None = None,
    current_user: CurrentUser = Depends(
        require_roles(Role.COMPANY_ADMIN, Role.RECRUITER, Role.PLATFORM_ADMIN)
    ),
    db: AsyncSession = Depends(get_db),
) -> list[QuestionBankResponse]:
    return await service.list_questions(db, current_user.company_id, skill=skill)


@router.post(
    "/question-bank",
    response_model=QuestionBankResponse,
    status_code=status.HTTP_201_CREATED,
)
async def add_question_bank_item(
    payload: QuestionBankCreateRequest,
    current_user: CurrentUser = Depends(
        require_roles(Role.COMPANY_ADMIN, Role.RECRUITER, Role.PLATFORM_ADMIN)
    ),
    db: AsyncSession = Depends(get_db),
) -> QuestionBankResponse:
    return await service.add_question(db, current_user, payload)


@router.get("/{job_id}", response_model=JobResponse)
async def get_job(
    job_id: str,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> JobResponse:
    return await service.get_job(db, current_user.company_id, job_id)


@router.patch("/{job_id}", response_model=JobResponse)
async def update_job(
    job_id: str,
    payload: JobUpdateRequest,
    current_user: CurrentUser = Depends(
        require_roles(Role.COMPANY_ADMIN, Role.RECRUITER, Role.PLATFORM_ADMIN)
    ),
    db: AsyncSession = Depends(get_db),
) -> JobResponse:
    return await service.update_job(db, current_user, job_id, payload)
