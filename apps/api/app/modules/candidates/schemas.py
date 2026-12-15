"""Pydantic schemas for Candidates, Resumes, and RAG Search."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, EmailStr, Field


class CandidateCreateRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=200)
    email: EmailStr
    phone: str = Field(default="", max_length=64)
    linkedin_url: str = Field(default="", max_length=255)
    consent_given: bool = True


class CandidateResponse(BaseModel):
    id: str
    company_id: str
    user_id: str | None
    full_name: str
    email: str
    phone: str
    linkedin_url: str
    consent_given: bool
    created_at: datetime


class ResumeResponse(BaseModel):
    id: str
    company_id: str
    candidate_id: str
    filename: str
    storage_key: str
    parse_status: str
    parsed_profile: dict[str, Any]
    chunk_count: int = 0
    created_at: datetime


class RAGSearchRequest(BaseModel):
    query: str = Field(min_length=2, max_length=500)
    top_k: int = Field(ge=1, le=20, default=5)
    source_type: str | None = None
    source_id: str | None = None


class RAGSearchHit(BaseModel):
    chunk_id: str
    source_type: str
    source_id: str
    page_num: int
    section_name: str
    content: str
    score: float
