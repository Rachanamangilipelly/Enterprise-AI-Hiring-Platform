"""Pydantic schemas for CodingChallenges and CodingSubmissions."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

SupportedLanguage = Literal[
    "python",
    "java",
    "javascript",
    "typescript",
    "cpp",
    "csharp",
    "go",
    "rust",
]


class TestCaseSchema(BaseModel):
    stdin: str
    expected_stdout: str
    is_hidden: bool = False


class CodingChallengeCreateRequest(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=10)
    difficulty: Literal["EASY", "MEDIUM", "HARD"] = "MEDIUM"
    starter_code: dict[str, str] = Field(default_factory=dict)
    test_cases: list[TestCaseSchema] = Field(default_factory=list)


class CodingChallengeResponse(BaseModel):
    id: str
    company_id: str
    title: str
    description: str
    difficulty: str
    starter_code: dict[str, str]
    sample_test_cases: list[dict[str, Any]]
    total_test_cases: int
    created_at: datetime


class CodingSubmitRequest(BaseModel):
    challenge_id: str
    interview_id: str | None = None
    application_id: str | None = None
    language: SupportedLanguage = "python"
    source_code: str = Field(min_length=1, max_length=50000)


class CodingSubmissionResponse(BaseModel):
    id: str
    company_id: str
    interview_id: str | None
    application_id: str | None
    challenge_id: str
    language: str
    source_code: str
    passed_tests: int
    total_tests: int
    judge0_result: dict[str, Any]
    ai_review: dict[str, Any]
    created_at: datetime
