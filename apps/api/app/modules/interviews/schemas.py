"""Pydantic schemas for Interviews, Turns, and Speech/LiveKit helpers."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class InterviewScheduleRequest(BaseModel):
    application_id: str
    mode: Literal["TEXT", "VOICE", "VIDEO"] = "TEXT"
    scheduled_at: datetime | None = None
    timezone: str = Field(default="UTC", max_length=64)


class InterviewTurnCreateRequest(BaseModel):
    content: str = Field(min_length=1, max_length=8000)


class InterviewTurnResponse(BaseModel):
    id: str
    interview_id: str
    turn_index: int
    speaker: str
    content: str
    question_type: str
    created_at: datetime


class InterviewResponse(BaseModel):
    id: str
    company_id: str
    application_id: str
    status: str
    mode: str
    scheduled_at: datetime | None
    timezone: str
    interview_plan: dict[str, Any]
    current_stage: str
    asked_questions: list[str]
    turns: list[InterviewTurnResponse] = Field(default_factory=list)
    candidate_name: str = ""
    job_title: str = ""
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime


class InterviewTurnReplyResponse(BaseModel):
    interview: InterviewResponse
    candidate_turn: InterviewTurnResponse
    ai_turn: InterviewTurnResponse


class LiveKitTokenResponse(BaseModel):
    room_name: str
    participant_identity: str
    token: str
    livekit_url: str
    mode: str
