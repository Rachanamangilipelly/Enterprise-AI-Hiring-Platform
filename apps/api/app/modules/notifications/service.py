"""Deterministic email notification and .ics calendar invitation service."""

from datetime import datetime, timedelta
from email.message import EmailMessage

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.logging import get_logger
from app.core.models_base import utc_now
from app.modules.notifications.models import BackgroundJob, NotificationLog

logger = get_logger(__name__)


def build_ics_invite(
    *,
    uid: str,
    summary: str,
    description: str,
    start_utc: datetime,
    duration_minutes: int = 45,
) -> str:
    """Generate an RFC 5545 .ics calendar invite in UTC."""
    end_utc = start_utc + timedelta(minutes=duration_minutes)
    fmt = "%Y%m%dT%H%M%SZ"
    return "\r\n".join(
        [
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            "PRODID:-//Enterprise AI Hiring Platform//EN",
            "BEGIN:VEVENT",
            f"UID:{uid}@aihiring.local",
            f"DTSTAMP:{utc_now().strftime(fmt)}",
            f"DTSTART:{start_utc.strftime(fmt)}",
            f"DTEND:{end_utc.strftime(fmt)}",
            f"SUMMARY:{summary}",
            f"DESCRIPTION:{description}",
            "END:VEVENT",
            "END:VCALENDAR",
            "",
        ]
    )


async def send_notification(
    db: AsyncSession,
    *,
    company_id: str,
    recipient_email: str,
    subject: str,
    body: str,
    channel: str = "email",
) -> NotificationLog:
    """Send deterministic email (console log or SMTP) and persist NotificationLog."""
    settings = get_settings()
    status_label = "SENT"

    if settings.email_provider == "smtp":
        try:
            import smtplib

            msg = EmailMessage()
            msg["From"] = settings.smtp_from
            msg["To"] = recipient_email
            msg["Subject"] = subject
            msg.set_content(body)
            with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=5) as smtp:
                smtp.send_message(msg)
        except Exception as exc:
            logger.warning("SMTP delivery failed, recording failure: %s", exc)
            status_label = "FAILED"
    else:
        logger.info(
            "Notification dispatched (console)",
            extra={"extra_data": {"to": recipient_email, "subject": subject}},
        )

    log = NotificationLog(
        company_id=company_id,
        recipient_email=recipient_email,
        subject=subject,
        body=body,
        channel=channel,
        status=status_label,
    )
    db.add(log)
    await db.flush()
    return log


async def list_notifications(db: AsyncSession, company_id: str) -> list[NotificationLog]:
    stmt = (
        select(NotificationLog)
        .where(NotificationLog.company_id == company_id)
        .order_by(NotificationLog.created_at.desc())
        .limit(100)
    )
    return list((await db.execute(stmt)).scalars().all())


async def list_background_jobs(db: AsyncSession, company_id: str) -> list[BackgroundJob]:
    stmt = (
        select(BackgroundJob)
        .where(BackgroundJob.company_id == company_id)
        .order_by(BackgroundJob.created_at.desc())
        .limit(50)
    )
    return list((await db.execute(stmt)).scalars().all())
