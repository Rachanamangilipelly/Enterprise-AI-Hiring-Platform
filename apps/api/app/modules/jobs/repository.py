"""Tenant-scoped repository for Jobs and Question Bank items."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.jobs.models import Job, QuestionBankItem


class JobRepository:
    """Data access for Job requisitions strictly filtered by company_id."""

    async def create(self, db: AsyncSession, job: Job) -> Job:
        db.add(job)
        await db.flush()
        return job

    async def get(self, db: AsyncSession, company_id: str, job_id: str) -> Job | None:
        stmt = select(Job).where(Job.company_id == company_id, Job.id == job_id)
        return (await db.execute(stmt)).scalar_one_or_none()

    async def list_by_company(
        self, db: AsyncSession, company_id: str, status_filter: str | None = None
    ) -> list[Job]:
        stmt = select(Job).where(Job.company_id == company_id)
        if status_filter:
            stmt = stmt.where(Job.status == status_filter)
        stmt = stmt.order_by(Job.created_at.desc())
        return list((await db.execute(stmt)).scalars().all())

    async def create_question(self, db: AsyncSession, item: QuestionBankItem) -> QuestionBankItem:
        db.add(item)
        await db.flush()
        return item

    async def list_questions(
        self, db: AsyncSession, company_id: str, skill: str | None = None
    ) -> list[QuestionBankItem]:
        stmt = select(QuestionBankItem).where(QuestionBankItem.company_id == company_id)
        if skill:
            stmt = stmt.where(QuestionBankItem.skill.ilike(f"%{skill}%"))
        stmt = stmt.order_by(QuestionBankItem.created_at.desc())
        return list((await db.execute(stmt)).scalars().all())
