"""Pydantic schemas for company tenant settings, quotas, and audit logs."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class RubricConfig(BaseModel):
    technical_weight: float = Field(ge=0.0, le=1.0, default=0.45)
    communication_weight: float = Field(ge=0.0, le=1.0, default=0.25)
    coding_weight: float = Field(ge=0.0, le=1.0, default=0.30)


class CompanyResponse(BaseModel):
    id: str
    name: str
    slug: str
    plan_tier: str
    monthly_ai_quota: int
    ai_calls_used: int
    default_rubric: dict[str, Any]
    created_at: datetime


class UpdateCompanySettingsRequest(BaseModel):
    plan_tier: str | None = None
    monthly_ai_quota: int | None = Field(default=None, ge=10, le=100000)
    default_rubric: RubricConfig | None = None


class AuditLogResponse(BaseModel):
    id: str
    company_id: str
    actor_user_id: str
    action: str
    resource_type: str
    resource_id: str
    details: dict[str, Any]
    summary: str
    created_at: datetime
