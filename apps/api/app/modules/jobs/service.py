"""Business logic for Job creation, RAG indexing, and Question Bank management."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.factory import get_llm_provider
from app.ai.rag.chunker import chunk_plain_text
from app.ai.rag.vector_store import TenantVectorStore
from app.core.exceptions import NotFoundError
from app.core.security import CurrentUser
from app.modules.companies.repository import CompanyRepository, record_audit_event
from app.modules.jobs.models import Job, QuestionBankItem
from app.modules.jobs.repository import JobRepository
from app.modules.jobs.schemas import (
    JobCreateRequest,
    JobResponse,
    JobUpdateRequest,
    QuestionBankCreateRequest,
    QuestionBankResponse,
)


def _to_job_response(job: Job) -> JobResponse:
    return JobResponse(
        id=job.id,
        company_id=job.company_id,
        created_by=job.created_by,
        title=job.title,
        department=job.department,
        location=job.location,
        employment_type=job.employment_type,
        description=job.description,
        required_skills=job.required_skills,
        min_years_experience=job.min_years_experience,
        rubric=job.rubric,
        status=job.status,
        created_at=job.created_at,
        updated_at=job.updated_at,
    )


class JobService:
    """Manages job requisitions, JD RAG indexing, and question bank items."""

    def __init__(self, repo: JobRepository | None = None) -> None:
        self.repo = repo or JobRepository()
        self.company_repo = CompanyRepository()

    async def create_job(
        self, db: AsyncSession, actor: CurrentUser, payload: JobCreateRequest
    ) -> JobResponse:
        company = await self.company_repo.get_by_id(db, actor.company_id)
        default_rubric = (
            company.default_rubric
            if company
            else {
                "technical_weight": 0.5,
                "communication_weight": 0.25,
                "coding_weight": 0.25,
            }
        )
        job = Job(
            company_id=actor.company_id,
            created_by=actor.user_id,
            title=payload.title.strip(),
            department=payload.department.strip(),
            location=payload.location.strip(),
            employment_type=payload.employment_type,
            description=payload.description.strip(),
            required_skills=payload.required_skills,
            min_years_experience=payload.min_years_experience,
            rubric=payload.rubric or default_rubric,
        )
        await self.repo.create(db, job)

        # Index job description into tenant-scoped RAG vector store
        jd_text = (
            f"Title: {job.title}\nSkills: {', '.join(job.required_skills)}\n\n{job.description}"
        )
        store = TenantVectorStore(get_llm_provider())
        await store.index_chunks(
            db,
            company_id=actor.company_id,
            source_type="JOB",
            source_id=job.id,
            chunks=chunk_plain_text(jd_text),
        )

        await record_audit_event(
            db,
            company_id=actor.company_id,
            actor_user_id=actor.user_id,
            action="JOB_CREATED",
            resource_type="job",
            resource_id=job.id,
            summary=f"Created job '{job.title}'",
        )
        await db.commit()
        await db.refresh(job)
        return _to_job_response(job)

    async def get_job(self, db: AsyncSession, company_id: str, job_id: str) -> JobResponse:
        job = await self.repo.get(db, company_id, job_id)
        if job is None:
            raise NotFoundError("Job not found")
        return _to_job_response(job)

    async def list_jobs(
        self, db: AsyncSession, company_id: str, status_filter: str | None = None
    ) -> list[JobResponse]:
        jobs = await self.repo.list_by_company(db, company_id, status_filter=status_filter)
        return [_to_job_response(j) for j in jobs]

    async def update_job(
        self, db: AsyncSession, actor: CurrentUser, job_id: str, payload: JobUpdateRequest
    ) -> JobResponse:
        job = await self.repo.get(db, actor.company_id, job_id)
        if job is None:
            raise NotFoundError("Job not found")
        if payload.title is not None:
            job.title = payload.title.strip()
        if payload.department is not None:
            job.department = payload.department.strip()
        if payload.location is not None:
            job.location = payload.location.strip()
        if payload.description is not None:
            job.description = payload.description.strip()
        if payload.required_skills is not None:
            job.required_skills = payload.required_skills
        if payload.status is not None:
            job.status = payload.status
        await db.commit()
        await db.refresh(job)
        return _to_job_response(job)

    async def add_question(
        self, db: AsyncSession, actor: CurrentUser, payload: QuestionBankCreateRequest
    ) -> QuestionBankResponse:
        item = QuestionBankItem(
            company_id=actor.company_id,
            category=payload.category,
            skill=payload.skill.strip(),
            difficulty=payload.difficulty,
            question_text=payload.question_text.strip(),
            expected_signals=payload.expected_signals,
        )
        await self.repo.create_question(db, item)
        await db.commit()
        await db.refresh(item)
        return QuestionBankResponse(
            id=item.id,
            company_id=item.company_id,
            category=item.category,
            skill=item.skill,
            difficulty=item.difficulty,
            question_text=item.question_text,
            expected_signals=item.expected_signals,
            created_at=item.created_at,
        )

    async def list_questions(
        self, db: AsyncSession, company_id: str, skill: str | None = None
    ) -> list[QuestionBankResponse]:
        items = await self.repo.list_questions(db, company_id, skill=skill)
        return [
            QuestionBankResponse(
                id=i.id,
                company_id=i.company_id,
                category=i.category,
                skill=i.skill,
                difficulty=i.difficulty,
                question_text=i.question_text,
                expected_signals=i.expected_signals,
                created_at=i.created_at,
            )
            for i in items
        ]
