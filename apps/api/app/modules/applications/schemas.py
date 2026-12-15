"""Pydantic schemas for Applications and explainable AI ScreeningResults."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel

ApplicationStage = Literal[
    "APPLIED",
    "SCREENING",
    "SHORTLISTED",
    "INTERVIEW_SCHEDULED",
    "INTERVIEWED",
    "ASSESSMENT",
    "OFFER",
    "REJECTED",
]


class ApplicationCreateRequest(BaseModel):
    job_id: str
    candidate_id: str
    resume_id: str | None = None


class ApplicationStageUpdateRequest(BaseModel):
    stage: ApplicationStage


class ScreeningResultResponse(BaseModel):
    id: str
    company_id: str
    application_id: str
    overall_score: float
    recommendation: str
    matched_skills: list[str]
    missing_skills: list[str]
    strengths: list[str]
    gaps: list[str]
    citations: list[dict[str, Any]]
    summary: str
    prompt_version: str
    created_at: datetime


class ApplicationResponse(BaseModel):
    id: str
    company_id: str
    job_id: str
    candidate_id: str
    resume_id: str | None
    stage: str
    job_title: str = ""
    candidate_name: str = ""
    candidate_email: str = ""
    screening: ScreeningResultResponse | None = None
    created_at: datetime
    updated_at: datetime
