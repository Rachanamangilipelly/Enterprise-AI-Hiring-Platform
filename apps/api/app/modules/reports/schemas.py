"""Pydantic schemas for InterviewReports, HR Human Override, and Analytics."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class ReportOverrideRequest(BaseModel):
    override_recommendation: Literal["STRONG_HIRE", "HIRE", "LEAN_NO", "NO_HIRE"]
    hr_notes: str = Field(min_length=3, max_length=4000)


class InterviewReportResponse(BaseModel):
    id: str
    company_id: str
    interview_id: str
    overall_score: float
    hiring_recommendation: str
    technical_score: float
    communication_score: float
    coding_score: float
    executive_summary: str
    rubric_breakdown: dict[str, Any]
    communication_analysis: dict[str, Any]
    evidence_highlights: list[str]
    risks_and_gaps: list[str]
    human_overridden: bool
    override_recommendation: str | None
    override_by_user_id: str | None
    hr_notes: str
    candidate_name: str = ""
    job_title: str = ""
    created_at: datetime
    updated_at: datetime


class AnalyticsSummaryResponse(BaseModel):
    total_jobs: int
    open_jobs: int
    total_candidates: int
    total_applications: int
    shortlisted_applications: int
    total_interviews: int
    completed_interviews: int
    total_reports: int
    avg_overall_score: float
    stage_breakdown: dict[str, int]
