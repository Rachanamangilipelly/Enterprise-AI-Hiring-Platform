"""FastAPI modular monolith entrypoint for the Enterprise AI Hiring Platform."""

import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse

import app.modules  # noqa: F401  -- ensure all ORM models register before init_db()
from app.core.config import get_settings
from app.core.database import init_db
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging, get_logger, request_id_ctx
from app.core.metrics import MetricsMiddleware, metrics_registry
from app.modules.applications.router import router as applications_router
from app.modules.assessments.router import router as assessments_router
from app.modules.auth.router import router as auth_router
from app.modules.candidates.router import router as candidates_router
from app.modules.companies.router import router as companies_router
from app.modules.interviews.router import router as interviews_router
from app.modules.jobs.router import router as jobs_router
from app.modules.notifications.router import router as notifications_router
from app.modules.reports.router import router as reports_router

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Initialize logging and database schema on startup."""
    settings = get_settings()
    configure_logging(settings.log_level)
    await init_db()
    logger.info(
        "Enterprise AI Hiring Platform API initialized",
        extra={"extra_data": {"env": settings.app_env}},
    )
    yield


def create_app() -> FastAPI:
    """Create and configure the FastAPI modular monolith application."""
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        description="Multi-tenant ATS + AI Resume Screening + RAG + LangGraph Interview + Judge0 Sandbox",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(MetricsMiddleware)

    @app.middleware("http")
    async def request_context_middleware(request: Request, call_next):
        req_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        token = request_id_ctx.set(req_id)
        try:
            response = await call_next(request)
            response.headers["X-Request-ID"] = req_id
            return response
        finally:
            request_id_ctx.reset(token)

    register_exception_handlers(app)

    @app.get("/health", tags=["System"])
    async def health() -> dict[str, str]:
        return {
            "status": "ok",
            "app": settings.app_name,
            "env": settings.app_env,
            "llm_provider": settings.llm_provider,
        }

    @app.get("/metrics", response_class=PlainTextResponse, tags=["System"])
    async def metrics() -> PlainTextResponse:
        return PlainTextResponse(metrics_registry.render_prometheus(), media_type="text/plain")

    app.include_router(auth_router)
    app.include_router(companies_router)
    app.include_router(jobs_router)
    app.include_router(candidates_router)
    app.include_router(applications_router)
    app.include_router(interviews_router)
    app.include_router(assessments_router)
    app.include_router(reports_router)
    app.include_router(notifications_router)

    return app


app = create_app()
