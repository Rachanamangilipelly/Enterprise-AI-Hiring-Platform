"""Explainable InterviewReport ORM model with HR human override fields."""

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.models_base import new_uuid, utc_now


class InterviewReport(Base):
    """Explainable AI scorecard with evidence quotes and HR override tracking."""

    __tablename__ = "interview_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    company_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("companies.id", ondelete="CASCADE"), index=True, nullable=False
    )
    interview_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("interviews.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False,
    )
    overall_score: Mapped[float] = mapped_column(Float, nullable=False)
    hiring_recommendation: Mapped[str] = mapped_column(String(32), nullable=False)
    technical_score: Mapped[float] = mapped_column(Float, nullable=False)
    communication_score: Mapped[float] = mapped_column(Float, nullable=False)
    coding_score: Mapped[float] = mapped_column(Float, nullable=False)
    executive_summary: Mapped[str] = mapped_column(Text, nullable=False)
    rubric_breakdown: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    communication_analysis: Mapped[dict[str, Any]] = mapped_column(
        JSON, default=dict, nullable=False
    )
    evidence_highlights: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    risks_and_gaps: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    human_overridden: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    override_recommendation: Mapped[str | None] = mapped_column(String(32), nullable=True)
    override_by_user_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    hr_notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )
