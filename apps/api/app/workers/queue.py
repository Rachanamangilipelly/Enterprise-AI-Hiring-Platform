"""Background worker queue abstraction tracking PENDING -> PROCESSING -> COMPLETED -> FAILED."""

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_session_factory
from app.core.logging import get_logger
from app.modules.notifications.models import BackgroundJob

logger = get_logger(__name__)


async def enqueue_background_job(
    db: AsyncSession,
    *,
    company_id: str,
    job_type: str,
    payload: dict[str, Any],
    coro_fn: Callable[[], Awaitable[dict[str, Any]]] | None = None,
) -> BackgroundJob:
    """Persist a BackgroundJob record and optionally execute asynchronously in-process or via Redis."""
    job = BackgroundJob(
        company_id=company_id,
        job_type=job_type,
        status="PENDING",
        payload=payload,
    )
    db.add(job)
    await db.commit()
    await db.refresh(job)

    settings = get_settings()
    if settings.redis_url and settings.app_env == "production":
        try:
            import redis.asyncio as aioredis

            client = aioredis.from_url(settings.redis_url)
            await client.lpush("ai_hiring_jobs", job.id)
            await client.aclose()
        except Exception as exc:
            logger.warning("Redis enqueue fallback to in-process task: %s", exc)

    if coro_fn is not None:
        asyncio.create_task(_run_tracked_job(job.id, coro_fn))

    return job


async def _run_tracked_job(job_id: str, coro_fn: Callable[[], Awaitable[dict[str, Any]]]) -> None:
    factory = get_session_factory()
    async with factory() as db:
        stmt = select(BackgroundJob).where(BackgroundJob.id == job_id)
        job = (await db.execute(stmt)).scalar_one_or_none()
        if job is None:
            return
        job.status = "PROCESSING"
        await db.commit()
        try:
            result = await coro_fn()
            job.status = "COMPLETED"
            job.result = result
        except Exception as exc:
            job.status = "FAILED"
            job.error_message = str(exc)
        await db.commit()
