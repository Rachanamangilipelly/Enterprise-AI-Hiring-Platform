"""Repository and service logic for tenant companies, quotas, and audit logs."""

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError, NotFoundError
from app.modules.companies.models import AuditLog, Company


class CompanyRepository:
    """Data access layer strictly scoped by company_id."""

    async def get_by_id(self, db: AsyncSession, company_id: str) -> Company | None:
        stmt = select(Company).where(Company.id == company_id)
        return (await db.execute(stmt)).scalar_one_or_none()

    async def get_by_slug(self, db: AsyncSession, slug: str) -> Company | None:
        stmt = select(Company).where(Company.slug == slug.lower().strip())
        return (await db.execute(stmt)).scalar_one_or_none()

    async def list_audit_logs(
        self, db: AsyncSession, company_id: str, limit: int = 100
    ) -> list[AuditLog]:
        stmt = (
            select(AuditLog)
            .where(AuditLog.company_id == company_id)
            .order_by(AuditLog.created_at.desc())
            .limit(limit)
        )
        return list((await db.execute(stmt)).scalars().all())


async def record_audit_event(
    db: AsyncSession,
    *,
    company_id: str,
    actor_user_id: str,
    action: str,
    resource_type: str,
    resource_id: str,
    summary: str,
    details: dict[str, Any] | None = None,
) -> AuditLog:
    """Append an immutable audit log entry inside the current transaction."""
    log = AuditLog(
        company_id=company_id,
        actor_user_id=actor_user_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        summary=summary,
        details=details or {},
    )
    db.add(log)
    await db.flush()
    return log


async def consume_ai_quota(db: AsyncSession, company_id: str, units: int = 1) -> None:
    """Enforce per-tenant monthly AI call quota before invoking LLM pipelines."""
    stmt = select(Company).where(Company.id == company_id)
    company = (await db.execute(stmt)).scalar_one_or_none()
    if company is None:
        raise NotFoundError("Company tenant not found")
    if company.ai_calls_used + units > company.monthly_ai_quota:
        raise AppError("Monthly tenant AI quota exceeded", status_code=429)
    company.ai_calls_used += units
    await db.flush()
