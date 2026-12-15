"""FastAPI routes for Notifications and Background Job status."""

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, EmailStr
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import CurrentUser, Role, get_current_user, require_roles
from app.modules.notifications.service import (
    list_background_jobs,
    list_notifications,
    send_notification,
)

router = APIRouter(prefix="/api/v1/notifications", tags=["Notifications & Workers"])


class SendNotificationRequest(BaseModel):
    recipient_email: EmailStr
    subject: str
    body: str


class NotificationResponse(BaseModel):
    id: str
    company_id: str
    recipient_email: str
    subject: str
    body: str
    channel: str
    status: str
    created_at: datetime


class BackgroundJobResponse(BaseModel):
    id: str
    company_id: str
    job_type: str
    status: str
    payload: dict[str, Any]
    result: dict[str, Any]
    error_message: str
    created_at: datetime


@router.get("", response_model=list[NotificationResponse])
async def get_notifications(
    current_user: CurrentUser = Depends(
        require_roles(Role.COMPANY_ADMIN, Role.RECRUITER, Role.PLATFORM_ADMIN)
    ),
    db: AsyncSession = Depends(get_db),
) -> list[NotificationResponse]:
    rows = await list_notifications(db, current_user.company_id)
    return [
        NotificationResponse(
            id=r.id,
            company_id=r.company_id,
            recipient_email=r.recipient_email,
            subject=r.subject,
            body=r.body,
            channel=r.channel,
            status=r.status,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.post("", response_model=NotificationResponse, status_code=status.HTTP_201_CREATED)
async def dispatch_notification(
    payload: SendNotificationRequest,
    current_user: CurrentUser = Depends(
        require_roles(Role.COMPANY_ADMIN, Role.RECRUITER, Role.PLATFORM_ADMIN)
    ),
    db: AsyncSession = Depends(get_db),
) -> NotificationResponse:
    row = await send_notification(
        db,
        company_id=current_user.company_id,
        recipient_email=str(payload.recipient_email),
        subject=payload.subject,
        body=payload.body,
    )
    await db.commit()
    await db.refresh(row)
    return NotificationResponse(
        id=row.id,
        company_id=row.company_id,
        recipient_email=row.recipient_email,
        subject=row.subject,
        body=row.body,
        channel=row.channel,
        status=row.status,
        created_at=row.created_at,
    )


@router.get("/jobs", response_model=list[BackgroundJobResponse])
async def get_background_jobs(
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[BackgroundJobResponse]:
    rows = await list_background_jobs(db, current_user.company_id)
    return [
        BackgroundJobResponse(
            id=r.id,
            company_id=r.company_id,
            job_type=r.job_type,
            status=r.status,
            payload=r.payload,
            result=r.result,
            error_message=r.error_message,
            created_at=r.created_at,
        )
        for r in rows
    ]
