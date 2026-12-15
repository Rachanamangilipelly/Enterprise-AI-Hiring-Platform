"""FastAPI routes for company settings, quotas, and immutable audit logs."""

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.exceptions import NotFoundError
from app.core.security import CurrentUser, Role, get_current_user, require_roles
from app.modules.companies.repository import CompanyRepository, record_audit_event
from app.modules.companies.schemas import (
    AuditLogResponse,
    CompanyResponse,
    UpdateCompanySettingsRequest,
)

router = APIRouter(prefix="/api/v1/companies", tags=["Companies"])
repo = CompanyRepository()


@router.get("/current", response_model=CompanyResponse)
async def get_current_company(
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> CompanyResponse:
    company = await repo.get_by_id(db, current_user.company_id)
    if company is None:
        raise NotFoundError("Company not found")
    return CompanyResponse(
        id=company.id,
        name=company.name,
        slug=company.slug,
        plan_tier=company.plan_tier,
        monthly_ai_quota=company.monthly_ai_quota,
        ai_calls_used=company.ai_calls_used,
        default_rubric=company.default_rubric,
        created_at=company.created_at,
    )


@router.patch("/current", response_model=CompanyResponse)
async def update_company_settings(
    payload: UpdateCompanySettingsRequest,
    current_user: CurrentUser = Depends(require_roles(Role.COMPANY_ADMIN, Role.PLATFORM_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> CompanyResponse:
    company = await repo.get_by_id(db, current_user.company_id)
    if company is None:
        raise NotFoundError("Company not found")

    if payload.plan_tier is not None:
        company.plan_tier = payload.plan_tier
    if payload.monthly_ai_quota is not None:
        company.monthly_ai_quota = payload.monthly_ai_quota
    if payload.default_rubric is not None:
        company.default_rubric = payload.default_rubric.model_dump()

    await record_audit_event(
        db,
        company_id=company.id,
        actor_user_id=current_user.user_id,
        action="COMPANY_SETTINGS_UPDATED",
        resource_type="company",
        resource_id=company.id,
        summary=f"Updated company settings/rubric by {current_user.email}",
    )
    await db.commit()
    await db.refresh(company)
    return CompanyResponse(
        id=company.id,
        name=company.name,
        slug=company.slug,
        plan_tier=company.plan_tier,
        monthly_ai_quota=company.monthly_ai_quota,
        ai_calls_used=company.ai_calls_used,
        default_rubric=company.default_rubric,
        created_at=company.created_at,
    )


@router.get("/current/audit-logs", response_model=list[AuditLogResponse])
async def get_audit_logs(
    current_user: CurrentUser = Depends(
        require_roles(Role.COMPANY_ADMIN, Role.RECRUITER, Role.PLATFORM_ADMIN)
    ),
    db: AsyncSession = Depends(get_db),
) -> list[AuditLogResponse]:
    logs = await repo.list_audit_logs(db, current_user.company_id)
    return [
        AuditLogResponse(
            id=log.id,
            company_id=log.company_id,
            actor_user_id=log.actor_user_id,
            action=log.action,
            resource_type=log.resource_type,
            resource_id=log.resource_id,
            details=log.details,
            summary=log.summary,
            created_at=log.created_at,
        )
        for log in logs
    ]
