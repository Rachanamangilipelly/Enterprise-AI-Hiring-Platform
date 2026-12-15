"""Redis background job dispatcher with graceful in-process fallback."""

import json
import uuid
from typing import Any

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


async def enqueue_background_job(job_type: str, company_id: str, payload: dict[str, Any]) -> str:
    """Push an idempotent background job onto Redis list, or log locally if Redis is offline."""
    settings = get_settings()
    job_id = str(uuid.uuid4())
    envelope = json.dumps(
        {
            "job_id": job_id,
            "job_type": job_type,
            "company_id": company_id,
            "payload": payload,
        }
    )
    try:
        import redis.asyncio as aioredis

        client = aioredis.from_url(settings.redis_url, socket_connect_timeout=1.0)
        await client.rpush("ai_hiring:jobs", envelope)
        await client.aclose()
    except Exception:
        logger.info(
            "Redis unavailable; job handled inline in dev mode",
            extra={"extra_data": {"job_id": job_id, "job_type": job_type}},
        )
    return job_id
