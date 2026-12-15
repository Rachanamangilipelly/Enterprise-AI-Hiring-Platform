"""Tenant-scoped repository for CodingChallenges and CodingSubmissions."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.assessments.models import CodingChallenge, CodingSubmission


class AssessmentRepository:
    """Data access strictly filtered by company_id."""

    async def create_challenge(
        self, db: AsyncSession, challenge: CodingChallenge
    ) -> CodingChallenge:
        db.add(challenge)
        await db.flush()
        return challenge

    async def get_challenge(
        self, db: AsyncSession, company_id: str, challenge_id: str
    ) -> CodingChallenge | None:
        stmt = select(CodingChallenge).where(
            CodingChallenge.company_id == company_id,
            CodingChallenge.id == challenge_id,
        )
        return (await db.execute(stmt)).scalar_one_or_none()

    async def list_challenges(self, db: AsyncSession, company_id: str) -> list[CodingChallenge]:
        stmt = (
            select(CodingChallenge)
            .where(CodingChallenge.company_id == company_id)
            .order_by(CodingChallenge.created_at.desc())
        )
        return list((await db.execute(stmt)).scalars().all())

    async def create_submission(self, db: AsyncSession, sub: CodingSubmission) -> CodingSubmission:
        db.add(sub)
        await db.flush()
        return sub

    async def list_submissions(
        self,
        db: AsyncSession,
        company_id: str,
        *,
        interview_id: str | None = None,
        application_id: str | None = None,
    ) -> list[CodingSubmission]:
        stmt = select(CodingSubmission).where(CodingSubmission.company_id == company_id)
        if interview_id:
            stmt = stmt.where(CodingSubmission.interview_id == interview_id)
        if application_id:
            stmt = stmt.where(CodingSubmission.application_id == application_id)
        stmt = stmt.order_by(CodingSubmission.created_at.desc())
        return list((await db.execute(stmt)).scalars().all())
