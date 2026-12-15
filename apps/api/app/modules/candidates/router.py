"""FastAPI routes for Candidates, secure PDF Resume upload, RAG search, and GDPR deletion."""

from fastapi import APIRouter, Depends, File, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import CurrentUser, Role, get_current_user, require_roles
from app.modules.candidates.schemas import (
    CandidateCreateRequest,
    CandidateResponse,
    RAGSearchHit,
    RAGSearchRequest,
    ResumeResponse,
)
from app.modules.candidates.service import CandidateService

router = APIRouter(prefix="/api/v1/candidates", tags=["Candidates & Resumes"])
service = CandidateService()


@router.post("", response_model=CandidateResponse, status_code=status.HTTP_201_CREATED)
async def create_candidate(
    payload: CandidateCreateRequest,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CandidateResponse:
    return await service.create_candidate(db, current_user, payload)


@router.post("/me", response_model=CandidateResponse)
async def get_or_create_my_candidate_profile(
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CandidateResponse:
    return await service.get_or_create_self_candidate(db, current_user)


@router.get("", response_model=list[CandidateResponse])
async def list_candidates(
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[CandidateResponse]:
    return await service.list_candidates(db, current_user)


@router.post(
    "/{candidate_id}/resumes",
    response_model=ResumeResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_resume(
    candidate_id: str,
    file: UploadFile = File(...),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ResumeResponse:
    pdf_bytes = await file.read()
    return await service.upload_and_parse_resume(
        db,
        current_user,
        candidate_id=candidate_id,
        filename=file.filename,
        pdf_bytes=pdf_bytes,
    )


@router.get("/{candidate_id}/resumes", response_model=list[ResumeResponse])
async def list_candidate_resumes(
    candidate_id: str,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[ResumeResponse]:
    return await service.list_resumes(db, current_user, candidate_id)


@router.post("/rag/search", response_model=list[RAGSearchHit])
async def search_tenant_rag(
    payload: RAGSearchRequest,
    current_user: CurrentUser = Depends(
        require_roles(Role.COMPANY_ADMIN, Role.RECRUITER, Role.PLATFORM_ADMIN)
    ),
    db: AsyncSession = Depends(get_db),
) -> list[RAGSearchHit]:
    return await service.search_rag(db, current_user, payload)


@router.delete("/{candidate_id}")
async def gdpr_delete_candidate(
    candidate_id: str,
    current_user: CurrentUser = Depends(
        require_roles(Role.COMPANY_ADMIN, Role.PLATFORM_ADMIN, Role.RECRUITER)
    ),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    return await service.delete_candidate_gdpr(db, current_user, candidate_id)
