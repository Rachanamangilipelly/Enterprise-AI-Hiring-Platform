"""Business logic for Candidate CRUD, secure PDF upload, AI parsing, RAG indexing, and GDPR delete."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.factory import get_llm_provider
from app.ai.pipelines.hiring_pipelines import parse_resume_profile
from app.ai.rag.chunker import chunk_pages
from app.ai.rag.pdf_extractor import extract_pdf_pages
from app.ai.rag.vector_store import TenantVectorStore
from app.core.config import get_settings
from app.core.exceptions import AppError, NotFoundError
from app.core.models_base import utc_now
from app.core.security import CurrentUser, Role
from app.core.storage import build_tenant_storage_key, get_storage_provider, validate_pdf_upload
from app.modules.candidates.models import Candidate, Resume
from app.modules.candidates.repository import CandidateRepository
from app.modules.candidates.schemas import (
    CandidateCreateRequest,
    CandidateResponse,
    RAGSearchHit,
    RAGSearchRequest,
    ResumeResponse,
)
from app.modules.companies.repository import consume_ai_quota, record_audit_event


def _to_candidate_response(c: Candidate) -> CandidateResponse:
    return CandidateResponse(
        id=c.id,
        company_id=c.company_id,
        user_id=c.user_id,
        full_name=c.full_name,
        email=c.email,
        phone=c.phone,
        linkedin_url=c.linkedin_url,
        consent_given=c.consent_given,
        created_at=c.created_at,
    )


class CandidateService:
    """Manages candidates, resume PDF ingestion, RAG chunking, and GDPR deletion."""

    def __init__(self, repo: CandidateRepository | None = None) -> None:
        self.repo = repo or CandidateRepository()

    async def create_candidate(
        self,
        db: AsyncSession,
        actor: CurrentUser,
        payload: CandidateCreateRequest,
    ) -> CandidateResponse:
        if not payload.consent_given:
            raise AppError("Candidate AI processing consent is required", status_code=400)
        candidate = Candidate(
            company_id=actor.company_id,
            user_id=actor.user_id if actor.role == Role.CANDIDATE else None,
            full_name=payload.full_name.strip(),
            email=payload.email.lower().strip(),
            phone=payload.phone.strip(),
            linkedin_url=payload.linkedin_url.strip(),
            consent_given=payload.consent_given,
            consent_timestamp=utc_now(),
        )
        await self.repo.create_candidate(db, candidate)
        await db.commit()
        await db.refresh(candidate)
        return _to_candidate_response(candidate)

    async def get_or_create_self_candidate(
        self, db: AsyncSession, actor: CurrentUser
    ) -> CandidateResponse:
        existing = await self.repo.get_candidate_by_user_or_email(
            db, actor.company_id, actor.user_id, actor.email
        )
        if existing is not None:
            return _to_candidate_response(existing)
        candidate = Candidate(
            company_id=actor.company_id,
            user_id=actor.user_id,
            full_name=actor.full_name or actor.email.split("@")[0],
            email=actor.email.lower(),
            consent_given=True,
            consent_timestamp=utc_now(),
        )
        await self.repo.create_candidate(db, candidate)
        await db.commit()
        await db.refresh(candidate)
        return _to_candidate_response(candidate)

    async def list_candidates(
        self, db: AsyncSession, actor: CurrentUser
    ) -> list[CandidateResponse]:
        if actor.role == Role.CANDIDATE:
            cand = await self.repo.get_candidate_by_user_or_email(
                db, actor.company_id, actor.user_id, actor.email
            )
            return [_to_candidate_response(cand)] if cand else []
        rows = await self.repo.list_candidates(db, actor.company_id)
        return [_to_candidate_response(c) for c in rows]

    async def upload_and_parse_resume(
        self,
        db: AsyncSession,
        actor: CurrentUser,
        *,
        candidate_id: str,
        filename: str | None,
        pdf_bytes: bytes,
    ) -> ResumeResponse:
        candidate = await self.repo.get_candidate(db, actor.company_id, candidate_id)
        if candidate is None:
            raise NotFoundError("Candidate not found")
        if actor.role == Role.CANDIDATE and candidate.user_id not in (actor.user_id, None):
            raise AppError("Cannot upload resume for another candidate", status_code=403)

        settings = get_settings()
        validate_pdf_upload(filename, pdf_bytes, settings.max_upload_bytes)
        await consume_ai_quota(db, actor.company_id, units=1)

        storage = get_storage_provider()
        storage_key = build_tenant_storage_key(actor.company_id, "resumes", "pdf")
        await storage.save(storage_key, pdf_bytes, content_type="application/pdf")

        pages = extract_pdf_pages(pdf_bytes)
        raw_text = "\n\n".join(f"[Page {p.page_num}]\n{p.text}" for p in pages)
        chunks = chunk_pages(pages)

        llm = get_llm_provider()
        parsed_profile = await parse_resume_profile(llm, raw_text)

        resume = Resume(
            company_id=actor.company_id,
            candidate_id=candidate.id,
            filename=filename or "resume.pdf",
            storage_key=storage_key,
            raw_text=raw_text,
            parsed_profile=parsed_profile.model_dump(),
            parse_status="COMPLETED",
        )
        await self.repo.create_resume(db, resume)

        store = TenantVectorStore(llm)
        stored_chunks = await store.index_chunks(
            db,
            company_id=actor.company_id,
            source_type="RESUME",
            source_id=resume.id,
            chunks=chunks,
        )

        await record_audit_event(
            db,
            company_id=actor.company_id,
            actor_user_id=actor.user_id,
            action="RESUME_UPLOADED_AND_PARSED",
            resource_type="resume",
            resource_id=resume.id,
            details={"candidate_id": candidate.id, "chunks": len(stored_chunks)},
            summary=f"Uploaded and indexed resume '{resume.filename}' ({len(stored_chunks)} chunks)",
        )
        await db.commit()
        await db.refresh(resume)

        return ResumeResponse(
            id=resume.id,
            company_id=resume.company_id,
            candidate_id=resume.candidate_id,
            filename=resume.filename,
            storage_key=resume.storage_key,
            parse_status=resume.parse_status,
            parsed_profile=resume.parsed_profile,
            chunk_count=len(stored_chunks),
            created_at=resume.created_at,
        )

    async def list_resumes(
        self, db: AsyncSession, actor: CurrentUser, candidate_id: str
    ) -> list[ResumeResponse]:
        candidate = await self.repo.get_candidate(db, actor.company_id, candidate_id)
        if candidate is None:
            raise NotFoundError("Candidate not found")
        resumes = await self.repo.list_resumes_for_candidate(db, actor.company_id, candidate_id)
        output: list[ResumeResponse] = []
        for r in resumes:
            cnt = await self.repo.count_chunks_for_resume(db, actor.company_id, r.id)
            output.append(
                ResumeResponse(
                    id=r.id,
                    company_id=r.company_id,
                    candidate_id=r.candidate_id,
                    filename=r.filename,
                    storage_key=r.storage_key,
                    parse_status=r.parse_status,
                    parsed_profile=r.parsed_profile,
                    chunk_count=cnt,
                    created_at=r.created_at,
                )
            )
        return output

    async def search_rag(
        self, db: AsyncSession, actor: CurrentUser, payload: RAGSearchRequest
    ) -> list[RAGSearchHit]:
        store = TenantVectorStore(get_llm_provider())
        hits = await store.search(
            db,
            company_id=actor.company_id,
            query=payload.query,
            top_k=payload.top_k,
            source_type=payload.source_type,
            source_id=payload.source_id,
        )
        return [
            RAGSearchHit(
                chunk_id=h.chunk_id,
                source_type=h.source_type,
                source_id=h.source_id,
                page_num=h.page_num,
                section_name=h.section_name,
                content=h.content,
                score=h.score,
            )
            for h in hits
        ]

    async def delete_candidate_gdpr(
        self, db: AsyncSession, actor: CurrentUser, candidate_id: str
    ) -> dict[str, str]:
        candidate = await self.repo.get_candidate(db, actor.company_id, candidate_id)
        if candidate is None:
            raise NotFoundError("Candidate not found")

        keys = await self.repo.delete_candidate_cascade(db, actor.company_id, candidate)
        storage = get_storage_provider()
        for key in keys:
            await storage.delete(key)

        await record_audit_event(
            db,
            company_id=actor.company_id,
            actor_user_id=actor.user_id,
            action="CANDIDATE_GDPR_DELETED",
            resource_type="candidate",
            resource_id=candidate_id,
            summary=f"Hard-deleted candidate {candidate_id} and {len(keys)} resume files",
        )
        await db.commit()
        return {"status": "deleted", "candidate_id": candidate_id}
