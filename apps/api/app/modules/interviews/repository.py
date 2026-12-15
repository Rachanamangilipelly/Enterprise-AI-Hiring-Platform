"""Tenant-scoped repository for Interviews and InterviewTurns."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.interviews.models import Interview, InterviewTurn


class InterviewRepository:
    """Data access strictly scoped by company_id."""

    async def create(self, db: AsyncSession, interview: Interview) -> Interview:
        db.add(interview)
        await db.flush()
        return interview

    async def get(self, db: AsyncSession, company_id: str, interview_id: str) -> Interview | None:
        stmt = select(Interview).where(
            Interview.company_id == company_id, Interview.id == interview_id
        )
        return (await db.execute(stmt)).scalar_one_or_none()

    async def list_by_company(
        self, db: AsyncSession, company_id: str, application_ids: list[str] | None = None
    ) -> list[Interview]:
        stmt = select(Interview).where(Interview.company_id == company_id)
        if application_ids is not None:
            if not application_ids:
                return []
            stmt = stmt.where(Interview.application_id.in_(application_ids))
        stmt = stmt.order_by(Interview.created_at.desc())
        return list((await db.execute(stmt)).scalars().all())

    async def list_turns(
        self, db: AsyncSession, company_id: str, interview_id: str
    ) -> list[InterviewTurn]:
        stmt = (
            select(InterviewTurn)
            .where(
                InterviewTurn.company_id == company_id,
                InterviewTurn.interview_id == interview_id,
            )
            .order_by(InterviewTurn.turn_index.asc())
        )
        return list((await db.execute(stmt)).scalars().all())

    async def add_turn(self, db: AsyncSession, turn: InterviewTurn) -> InterviewTurn:
        db.add(turn)
        await db.flush()
        return turn
