"""Tenant-scoped repository for Candidates, Resumes, and DocumentChunks."""

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.candidates.models import Candidate, DocumentChunk, Resume


class CandidateRepository:
    """Data access strictly filtered by company_id."""

    async def create_candidate(self, db: AsyncSession, candidate: Candidate) -> Candidate:
        db.add(candidate)
        await db.flush()
        return candidate

    async def get_candidate(
        self, db: AsyncSession, company_id: str, candidate_id: str
    ) -> Candidate | None:
        stmt = select(Candidate).where(
            Candidate.company_id == company_id, Candidate.id == candidate_id
        )
        return (await db.execute(stmt)).scalar_one_or_none()

    async def get_candidate_by_user_or_email(
        self, db: AsyncSession, company_id: str, user_id: str, email: str
    ) -> Candidate | None:
        stmt = select(Candidate).where(
            Candidate.company_id == company_id,
            (Candidate.user_id == user_id) | (Candidate.email == email.lower().strip()),
        )
        return (await db.execute(stmt)).scalar_one_or_none()

    async def list_candidates(self, db: AsyncSession, company_id: str) -> list[Candidate]:
        stmt = (
            select(Candidate)
            .where(Candidate.company_id == company_id)
            .order_by(Candidate.created_at.desc())
        )
        return list((await db.execute(stmt)).scalars().all())

    async def create_resume(self, db: AsyncSession, resume: Resume) -> Resume:
        db.add(resume)
        await db.flush()
        return resume

    async def get_resume(self, db: AsyncSession, company_id: str, resume_id: str) -> Resume | None:
        stmt = select(Resume).where(Resume.company_id == company_id, Resume.id == resume_id)
        return (await db.execute(stmt)).scalar_one_or_none()

    async def list_resumes_for_candidate(
        self, db: AsyncSession, company_id: str, candidate_id: str
    ) -> list[Resume]:
        stmt = (
            select(Resume)
            .where(Resume.company_id == company_id, Resume.candidate_id == candidate_id)
            .order_by(Resume.created_at.desc())
        )
        return list((await db.execute(stmt)).scalars().all())

    async def count_chunks_for_resume(
        self, db: AsyncSession, company_id: str, resume_id: str
    ) -> int:
        stmt = select(func.count(DocumentChunk.id)).where(
            DocumentChunk.company_id == company_id,
            DocumentChunk.source_type == "RESUME",
            DocumentChunk.source_id == resume_id,
        )
        return int((await db.execute(stmt)).scalar_one() or 0)

    async def delete_candidate_cascade(
        self, db: AsyncSession, company_id: str, candidate: Candidate
    ) -> list[str]:
        resumes = await self.list_resumes_for_candidate(db, company_id, candidate.id)
        storage_keys = [r.storage_key for r in resumes]
        resume_ids = [r.id for r in resumes]
        if resume_ids:
            await db.execute(
                delete(DocumentChunk).where(
                    DocumentChunk.company_id == company_id,
                    DocumentChunk.source_type == "RESUME",
                    DocumentChunk.source_id.in_(resume_ids),
                )
            )
        await db.delete(candidate)
        await db.flush()
        return storage_keys
