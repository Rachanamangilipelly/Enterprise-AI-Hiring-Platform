"""FastAPI routes for Coding Assessments (Monaco + Judge0 + LangGraph review)."""

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import CurrentUser, Role, get_current_user, require_roles
from app.modules.assessments.schemas import (
    CodingChallengeCreateRequest,
    CodingChallengeResponse,
    CodingSubmissionResponse,
    CodingSubmitRequest,
)
from app.modules.assessments.service import AssessmentService

router = APIRouter(prefix="/api/v1/assessments", tags=["Coding Assessments"])
service = AssessmentService()


@router.post(
    "/challenges",
    response_model=CodingChallengeResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_challenge(
    payload: CodingChallengeCreateRequest,
    current_user: CurrentUser = Depends(
        require_roles(Role.COMPANY_ADMIN, Role.RECRUITER, Role.PLATFORM_ADMIN)
    ),
    db: AsyncSession = Depends(get_db),
) -> CodingChallengeResponse:
    return await service.create_challenge(db, current_user, payload)


@router.get("/challenges", response_model=list[CodingChallengeResponse])
async def list_challenges(
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[CodingChallengeResponse]:
    return await service.list_challenges(db, current_user.company_id)


@router.post(
    "/submit",
    response_model=CodingSubmissionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def submit_code(
    payload: CodingSubmitRequest,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CodingSubmissionResponse:
    return await service.submit_code(db, current_user, payload)


@router.get("/submissions", response_model=list[CodingSubmissionResponse])
async def list_submissions(
    interview_id: str | None = Query(default=None),
    application_id: str | None = Query(default=None),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[CodingSubmissionResponse]:
    return await service.list_submissions(
        db, current_user.company_id, interview_id=interview_id, application_id=application_id
    )
