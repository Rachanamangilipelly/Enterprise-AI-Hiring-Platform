"""Job posting and Question Bank ORM models."""

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, DateTime, Float, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.models_base import new_uuid, utc_now


class Job(Base):
    """Job requisition owned by a tenant company."""

    __tablename__ = "jobs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    company_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("companies.id", ondelete="CASCADE"), index=True, nullable=False
    )
    created_by: Mapped[str] = mapped_column(String(36), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    department: Mapped[str] = mapped_column(String(120), default="Engineering", nullable=False)
    location: Mapped[str] = mapped_column(String(120), default="Remote", nullable=False)
    employment_type: Mapped[str] = mapped_column(String(40), default="FULL_TIME", nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    required_skills: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    min_years_experience: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    rubric: Mapped[dict[str, Any]] = mapped_column(
        JSON,
        default=lambda: {
            "technical_weight": 0.5,
            "communication_weight": 0.25,
            "coding_weight": 0.25,
        },
        nullable=False,
    )
    status: Mapped[str] = mapped_column(String(32), default="OPEN", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )


class QuestionBankItem(Base):
    """Tenant-curated technical/behavioral/situational question bank entry."""

    __tablename__ = "question_bank_items"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    company_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("companies.id", ondelete="CASCADE"), index=True, nullable=False
    )
    category: Mapped[str] = mapped_column(String(40), default="TECHNICAL", nullable=False)
    skill: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    difficulty: Mapped[str] = mapped_column(String(32), default="MEDIUM", nullable=False)
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    expected_signals: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False
    )
