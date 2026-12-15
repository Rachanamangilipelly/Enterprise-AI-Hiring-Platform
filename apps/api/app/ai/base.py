"""Provider-agnostic LLM gateway contract using Python typing.Protocol."""

from collections.abc import AsyncIterator
from typing import Literal, Protocol, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T", bound=BaseModel)


class LLMMessage(BaseModel):
    """Normalized chat message across all LLM providers."""

    role: Literal["system", "user", "assistant"]
    content: str


class LLMResponse(BaseModel):
    """Normalized text generation response."""

    text: str
    model: str
    provider: str
    tokens_used: int = 0


class EmbeddingResponse(BaseModel):
    """Normalized vector embedding response."""

    vector: list[float]
    model: str
    provider: str


class BaseLLMProvider(Protocol):
    """Abstract contract for LLM + Embedding adapters (Mock, Gemini, Claude, OpenAI)."""

    provider_name: str

    async def generate_text(
        self,
        messages: list[LLMMessage],
        temperature: float = 0.2,
    ) -> LLMResponse: ...

    async def generate_structured(
        self,
        messages: list[LLMMessage],
        response_schema: type[T],
        temperature: float = 0.1,
    ) -> T: ...

    def stream_text(
        self,
        messages: list[LLMMessage],
        temperature: float = 0.3,
    ) -> AsyncIterator[str]: ...

    async def embed(self, text: str, dim: int = 768) -> EmbeddingResponse: ...

    async def embed_batch(self, texts: list[str], dim: int = 768) -> list[EmbeddingResponse]: ...


class ParsedResumeProfile(BaseModel):
    """Structured resume extraction output schema."""

    full_name: str = ""
    email: str = ""
    phone: str = ""
    summary: str = ""
    years_experience: float = 0.0
    skills: list[str] = Field(default_factory=list)
    experience: list[dict[str, str]] = Field(default_factory=list)
    education: list[dict[str, str]] = Field(default_factory=list)
    projects: list[str] = Field(default_factory=list)


class EvidenceCitation(BaseModel):
    """Verifiable quote from a source document chunk."""

    chunk_id: str
    quote: str
    page_num: int = 1
    relevance_note: str = ""


class ScreeningOutput(BaseModel):
    """Explainable AI resume screening result."""

    overall_score: float = Field(ge=0.0, le=100.0)
    recommendation: Literal["STRONG_MATCH", "GOOD_MATCH", "PARTIAL_MATCH", "WEAK_MATCH"]
    matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    strengths: list[str] = Field(default_factory=list)
    gaps: list[str] = Field(default_factory=list)
    citations: list[EvidenceCitation] = Field(default_factory=list)
    summary: str = ""


class PlannedQuestion(BaseModel):
    """Single planned interview question with category and target skill."""

    question: str
    category: Literal["TECHNICAL", "BEHAVIORAL", "SITUATIONAL", "CODING"]
    target_skill: str
    rationale: str = ""


class InterviewPlanOutput(BaseModel):
    """Structured interview plan tailored to resume gaps and job requirements."""

    focus_areas: list[str] = Field(default_factory=list)
    questions: list[PlannedQuestion] = Field(default_factory=list)


class CommunicationAnalysisOutput(BaseModel):
    """Transcript-only communication evaluation (strictly zero audio/facial bias)."""

    clarity_score: float = Field(ge=0.0, le=100.0)
    structure_score: float = Field(ge=0.0, le=100.0)
    technical_precision_score: float = Field(ge=0.0, le=100.0)
    strengths: list[str] = Field(default_factory=list)
    improvements: list[str] = Field(default_factory=list)
    evidence_quotes: list[str] = Field(default_factory=list)


class CodingReviewOutput(BaseModel):
    """Explainable coding assessment review generated from code + Judge0 results."""

    code_quality_score: float = Field(ge=0.0, le=100.0)
    time_complexity: str
    space_complexity: str
    edge_case_handling: str
    strengths: list[str] = Field(default_factory=list)
    improvements: list[str] = Field(default_factory=list)


class FinalReportOutput(BaseModel):
    """Comprehensive explainable candidate scorecard for HR review."""

    overall_score: float = Field(ge=0.0, le=100.0)
    hiring_recommendation: Literal["STRONG_HIRE", "HIRE", "LEAN_NO", "NO_HIRE"]
    technical_score: float = Field(ge=0.0, le=100.0)
    communication_score: float = Field(ge=0.0, le=100.0)
    coding_score: float = Field(ge=0.0, le=100.0)
    executive_summary: str
    evidence_highlights: list[str] = Field(default_factory=list)
    risks_and_gaps: list[str] = Field(default_factory=list)
