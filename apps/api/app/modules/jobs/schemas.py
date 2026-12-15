"""Pydantic schemas for Job requisitions and Question Bank items."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class JobCreateRequest(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    department: str = Field(default="Engineering", max_length=120)
    location: str = Field(default="Remote", max_length=120)
    employment_type: Literal["FULL_TIME", "PART_TIME", "CONTRACT"] = "FULL_TIME"
    description: str = Field(min_length=20)
    required_skills: list[str] = Field(default_factory=list)
    min_years_experience: float = Field(ge=0.0, le=50.0, default=0.0)
    rubric: dict[str, Any] | None = None


class JobUpdateRequest(BaseModel):
    title: str | None = None
    department: str | None = None
    location: str | None = None
    description: str | None = None
    required_skills: list[str] | None = None
    status: Literal["OPEN", "PAUSED", "CLOSED"] | None = None


class JobResponse(BaseModel):
    id: str
    company_id: str
    created_by: str
    title: str
    department: str
    location: str
    employment_type: str
    description: str
    required_skills: list[str]
    min_years_experience: float
    rubric: dict[str, Any]
    status: str
    created_at: datetime
    updated_at: datetime


class QuestionBankCreateRequest(BaseModel):
    category: Literal["TECHNICAL", "BEHAVIORAL", "SITUATIONAL", "CODING"] = "TECHNICAL"
    skill: str = Field(min_length=1, max_length=100)
    difficulty: Literal["EASY", "MEDIUM", "HARD"] = "MEDIUM"
    question_text: str = Field(min_length=10)
    expected_signals: list[str] = Field(default_factory=list)


class QuestionBankResponse(BaseModel):
    id: str
    company_id: str
    category: str
    skill: str
    difficulty: str
    question_text: str
    expected_signals: list[str]
    created_at: datetime
