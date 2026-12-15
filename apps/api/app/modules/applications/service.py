"""Application pipeline and RAG-grounded explainable AI screening service."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.factory import get_llm_provider
from app.ai.pipelines.hiring_pipelines import PROMPT_VERSION, screen_resume_against_job
from app.ai.rag.vector_store import TenantVectorStore
from app.core.exceptions import AppError, ConflictError, NotFoundError
from app.core.security import CurrentUser, Role
from app.modules.applications.models import Application, ScreeningResult
from app.modules.applications.repository import ApplicationRepository
from app.modules.applications.schemas import (
    ApplicationCreateRequest,
    ApplicationResponse,
    ApplicationStageUpdateRequest,
    ScreeningResultResponse,
)
from app.modules.candidates.repository import CandidateRepository
from app.modules.companies.repository import consume_ai_quota, record_audit_event
from app.modules.jobs.repository import JobRepository


def _to_screening_response(s: ScreeningResult) -> ScreeningResultResponse:
    return ScreeningResultResponse(
        id=s.id,
        company_id=s.company_id,
        application_id=s.application_id,
        overall_score=s.overall_score,
        recommendation=s.recommendation,
        matched_skills=s.matched_skills,
        missing_skills=s.missing_skills,
        strengths=s.strengths,
        gaps=s.gaps,
        citations=s.citations,
        summary=s.summary,
        prompt_version=s.prompt_version,
        created_at=s.created_at,
    )


class ApplicationService:
    """Manages job applications, pipeline transitions, and AI resume screening."""

    def __init__(self, repo: ApplicationRepository | None = None) -> None:
        self.repo = repo or ApplicationRepository()
        self.job_repo = JobRepository()
        self.cand_repo = CandidateRepository()

    async def _enrich_application(
        self, db: AsyncSession, app_row: Application
    ) -> ApplicationResponse:
        job = await self.job_repo.get(db, app_row.company_id, app_row.job_id)
        cand = await self.cand_repo.get_candidate(db, app_row.company_id, app_row.candidate_id)
        screening = await self.repo.get_screening(db, app_row.company_id, app_row.id)
        return ApplicationResponse(
            id=app_row.id,
            company_id=app_row.company_id,
            job_id=app_row.job_id,
            candidate_id=app_row.candidate_id,
            resume_id=app_row.resume_id,
            stage=app_row.stage,
            job_title=job.title if job else "",
            candidate_name=cand.full_name if cand else "",
            candidate_email=cand.email if cand else "",
            screening=_to_screening_response(screening) if screening else None,
            created_at=app_row.created_at,
            updated_at=app_row.updated_at,
        )

    async def create_application(
        self, db: AsyncSession, actor: CurrentUser, payload: ApplicationCreateRequest
    ) -> ApplicationResponse:
        job = await self.job_repo.get(db, actor.company_id, payload.job_id)
        if job is None:
            raise NotFoundError("Job not found")
        cand = await self.cand_repo.get_candidate(db, actor.company_id, payload.candidate_id)
        if cand is None:
            raise NotFoundError("Candidate not found")
        if actor.role == Role.CANDIDATE and cand.user_id not in (actor.user_id, None):
            raise AppError("Cannot apply on behalf of another candidate", status_code=403)

        existing = await self.repo.get_existing(
            db, actor.company_id, payload.job_id, payload.candidate_id
        )
        if existing is not None:
            raise ConflictError("Candidate has already applied to this job")

        resume_id = payload.resume_id
        if resume_id is None:
            resumes = await self.cand_repo.list_resumes_for_candidate(db, actor.company_id, cand.id)
            if resumes:
                resume_id = resumes[0].id
        else:
            res = await self.cand_repo.get_resume(db, actor.company_id, resume_id)
            if res is None:
                raise NotFoundError("Resume not found")

        app_row = Application(
            company_id=actor.company_id,
            job_id=job.id,
            candidate_id=cand.id,
            resume_id=resume_id,
            stage="APPLIED",
        )
        await self.repo.create(db, app_row)
        await db.commit()
        await db.refresh(app_row)
        return await self._enrich_application(db, app_row)

    async def list_applications(
        self, db: AsyncSession, actor: CurrentUser, job_id: str | None = None
    ) -> list[ApplicationResponse]:
        candidate_filter: str | None = None
        if actor.role == Role.CANDIDATE:
            cand = await self.cand_repo.get_candidate_by_user_or_email(
                db, actor.company_id, actor.user_id, actor.email
            )
            if cand is None:
                return []
            candidate_filter = cand.id

        rows = await self.repo.list_by_company(
            db, actor.company_id, job_id=job_id, candidate_id=candidate_filter
        )
        return [await self._enrich_application(db, r) for r in rows]

    async def update_stage(
        self,
        db: AsyncSession,
        actor: CurrentUser,
        application_id: str,
        payload: ApplicationStageUpdateRequest,
    ) -> ApplicationResponse:
        app_row = await self.repo.get(db, actor.company_id, application_id)
        if app_row is None:
            raise NotFoundError("Application not found")
        old_stage = app_row.stage
        app_row.stage = payload.stage
        await record_audit_event(
            db,
            company_id=actor.company_id,
            actor_user_id=actor.user_id,
            action="APPLICATION_STAGE_CHANGED",
            resource_type="application",
            resource_id=app_row.id,
            details={"from": old_stage, "to": payload.stage},
            summary=f"Moved application {app_row.id} from {old_stage} to {payload.stage}",
        )
        await db.commit()
        await db.refresh(app_row)
        return await self._enrich_application(db, app_row)

    async def run_ai_screening(
        self, db: AsyncSession, actor: CurrentUser, application_id: str
    ) -> ScreeningResultResponse:
        app_row = await self.repo.get(db, actor.company_id, application_id)
        if app_row is None:
            raise NotFoundError("Application not found")
        job = await self.job_repo.get(db, actor.company_id, app_row.job_id)
        if job is None:
            raise NotFoundError("Job not found")

        resume = None
        if app_row.resume_id:
            resume = await self.cand_repo.get_resume(db, actor.company_id, app_row.resume_id)
        if resume is None:
            resumes = await self.cand_repo.list_resumes_for_candidate(
                db, actor.company_id, app_row.candidate_id
            )
            resume = resumes[0] if resumes else None
        if resume is None:
            raise AppError("Candidate has no uploaded resume to screen", status_code=400)

        await consume_ai_quota(db, actor.company_id, units=1)

        llm = get_llm_provider()
        store = TenantVectorStore(llm)
        query = f"{job.title} {' '.join(job.required_skills)} {job.description[:400]}"
        retrieved = await store.search(
            db,
            company_id=actor.company_id,
            query=query,
            top_k=5,
            source_type="RESUME",
            source_id=resume.id,
        )

        output = await screen_resume_against_job(
            llm,
            job_title=job.title,
            required_skills=job.required_skills,
            job_description=job.description,
            retrieved_chunks=retrieved,
            fallback_resume_text=resume.raw_text,
        )

        existing = await self.repo.get_screening(db, actor.company_id, app_row.id)
        if existing is None:
            screening = ScreeningResult(
                company_id=actor.company_id,
                application_id=app_row.id,
                overall_score=output.overall_score,
                recommendation=output.recommendation,
                matched_skills=output.matched_skills,
                missing_skills=output.missing_skills,
                strengths=output.strengths,
                gaps=output.gaps,
                citations=[c.model_dump() for c in output.citations],
                summary=output.summary,
                prompt_version=PROMPT_VERSION,
            )
            await self.repo.save_screening(db, screening)
        else:
            existing.overall_score = output.overall_score
            existing.recommendation = output.recommendation
            existing.matched_skills = output.matched_skills
            existing.missing_skills = output.missing_skills
            existing.strengths = output.strengths
            existing.gaps = output.gaps
            existing.citations = [c.model_dump() for c in output.citations]
            existing.summary = output.summary
            existing.prompt_version = PROMPT_VERSION
            screening = existing

        app_row.stage = (
            "SHORTLISTED"
            if output.recommendation in ("STRONG_MATCH", "GOOD_MATCH")
            else "SCREENING"
        )
        await record_audit_event(
            db,
            company_id=actor.company_id,
            actor_user_id=actor.user_id,
            action="AI_RESUME_SCREENED",
            resource_type="application",
            resource_id=app_row.id,
            details={"score": output.overall_score, "recommendation": output.recommendation},
            summary=f"Screened application {app_row.id}: {output.recommendation} ({output.overall_score})",
        )
        await db.commit()
        await db.refresh(screening)
        return _to_screening_response(screening)
