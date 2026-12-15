"""Tenant-scoped repository for Applications and ScreeningResults."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.applications.models import Application, ScreeningResult


class ApplicationRepository:
    """Data access strictly filtered by company_id."""

    async def create(self, db: AsyncSession, app_row: Application) -> Application:
        db.add(app_row)
        await db.flush()
        return app_row

    async def get(
        self, db: AsyncSession, company_id: str, application_id: str
    ) -> Application | None:
        stmt = select(Application).where(
            Application.company_id == company_id, Application.id == application_id
        )
        return (await db.execute(stmt)).scalar_one_or_none()

    async def get_existing(
        self, db: AsyncSession, company_id: str, job_id: str, candidate_id: str
    ) -> Application | None:
        stmt = select(Application).where(
            Application.company_id == company_id,
            Application.job_id == job_id,
            Application.candidate_id == candidate_id,
        )
        return (await db.execute(stmt)).scalar_one_or_none()

    async def list_by_company(
        self,
        db: AsyncSession,
        company_id: str,
        *,
        job_id: str | None = None,
        candidate_id: str | None = None,
    ) -> list[Application]:
        stmt = select(Application).where(Application.company_id == company_id)
        if job_id:
            stmt = stmt.where(Application.job_id == job_id)
        if candidate_id:
            stmt = stmt.where(Application.candidate_id == candidate_id)
        stmt = stmt.order_by(Application.created_at.desc())
        return list((await db.execute(stmt)).scalars().all())

    async def get_screening(
        self, db: AsyncSession, company_id: str, application_id: str
    ) -> ScreeningResult | None:
        stmt = select(ScreeningResult).where(
            ScreeningResult.company_id == company_id,
            ScreeningResult.application_id == application_id,
        )
        return (await db.execute(stmt)).scalar_one_or_none()

    async def save_screening(self, db: AsyncSession, screening: ScreeningResult) -> ScreeningResult:
        db.add(screening)
        await db.flush()
        return screening
