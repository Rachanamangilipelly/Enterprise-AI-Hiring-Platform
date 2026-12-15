"""Deterministic offline MockLLMProvider for zero-cost development and pytest suites."""

import hashlib
import math
import re
from collections.abc import AsyncIterator
from typing import TypeVar

from pydantic import BaseModel

from app.ai.base import (
    CodingReviewOutput,
    CommunicationAnalysisOutput,
    EmbeddingResponse,
    EvidenceCitation,
    FinalReportOutput,
    InterviewPlanOutput,
    LLMMessage,
    LLMResponse,
    ParsedResumeProfile,
    PlannedQuestion,
    ScreeningOutput,
)
from app.core.metrics import metrics_registry

T = TypeVar("T", bound=BaseModel)

KNOWN_SKILLS = [
    "Python",
    "FastAPI",
    "PostgreSQL",
    "pgvector",
    "SQLAlchemy",
    "Next.js",
    "React",
    "TypeScript",
    "Docker",
    "AWS",
    "Redis",
    "LangGraph",
    "LangChain",
    "RAG",
    "Kubernetes",
    "Java",
    "Go",
    "Rust",
]


def _deterministic_embedding(text: str, dim: int = 768) -> list[float]:
    """Generate a normalized deterministic bag-of-trigrams vector for offline RAG similarity."""
    vec = [0.0] * dim
    tokens = re.findall(r"[a-z0-9_+#.]+", text.lower())
    if not tokens:
        vec[0] = 1.0
        return vec
    for tok in tokens:
        h = int(hashlib.sha256(tok.encode("utf-8")).hexdigest(), 16)
        idx = h % dim
        sign = 1.0 if ((h >> 8) & 1) == 0 else -1.0
        vec[idx] += sign
        # Also hash character trigrams for partial skill matching
        for i in range(max(0, len(tok) - 2)):
            tri = tok[i : i + 3]
            th = int(hashlib.md5(tri.encode("utf-8")).hexdigest(), 16)
            vec[th % dim] += 0.35
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


class MockLLMProvider:
    """Offline deterministic provider implementing BaseLLMProvider Protocol."""

    provider_name = "mock"
    model_name = "mock-enterprise-llm-v1"

    async def generate_text(
        self,
        messages: list[LLMMessage],
        temperature: float = 0.2,
    ) -> LLMResponse:
        prompt_text = "\n".join(m.content for m in messages)
        tokens = max(12, len(prompt_text.split()) // 2)
        metrics_registry.record_llm(self.provider_name, tokens)

        lower = prompt_text.lower()
        if "introduce yourself" in lower or "first turn" in lower:
            reply = (
                "Hello! I am your AI Technical Interviewer. Note that this session is an AI-assisted "
                "first-round screening reviewed by the hiring team. Today we will cover your background, "
                "technical problem solving, behavioral scenarios, and coding skills. "
                "To start, could you walk me through a backend or AI system you designed recently?"
            )
        elif "follow-up" in lower or "probe" in lower:
            reply = (
                "Thank you for sharing that context. Looking closely at the architecture you described, "
                "what specific bottlenecks or failure modes did you encounter, and how did you measure "
                "the impact of your solution?"
            )
        elif "closing" in lower or "conclude" in lower:
            reply = (
                "Thank you for completing all rounds of this interview! Your transcript and assessment "
                "results will now be compiled into an explainable scorecard for the HR hiring team."
            )
        else:
            reply = (
                "Based on the retrieved context, the candidate demonstrates practical experience aligned "
                "with the role requirements, supported by concrete implementation details."
            )

        return LLMResponse(
            text=reply,
            model=self.model_name,
            provider=self.provider_name,
            tokens_used=tokens,
        )

    async def generate_structured(
        self,
        messages: list[LLMMessage],
        response_schema: type[T],
        temperature: float = 0.1,
    ) -> T:
        combined = "\n".join(m.content for m in messages)
        metrics_registry.record_llm(self.provider_name, max(20, len(combined.split())))
        lower = combined.lower()

        if response_schema is ParsedResumeProfile:
            found_skills = [s for s in KNOWN_SKILLS if s.lower() in lower]
            if not found_skills:
                found_skills = ["Python", "SQL", "REST APIs"]
            email_match = re.search(r"[\w.+-]+@[\w-]+\.[\w.-]+", combined)
            lines = [ln.strip() for ln in combined.splitlines() if ln.strip()]
            candidate_name = lines[0][:60] if lines else "Candidate Profile"
            if candidate_name.lower().startswith("extract"):
                candidate_name = "Candidate Profile"
            return ParsedResumeProfile(
                full_name=candidate_name,
                email=email_match.group(0) if email_match else "",
                summary=combined[:280].strip(),
                years_experience=3.5 if "senior" in lower else 2.0,
                skills=found_skills,
                experience=[{"role": "Software Engineer", "highlights": combined[:200].strip()}],
                education=[{"degree": "B.Tech / B.S. Computer Science"}],
                projects=["AI & Distributed Systems Platform"],
            )  # type: ignore[return-value]

        if response_schema is ScreeningOutput:
            req_section = (
                combined.split("REQUIRED_SKILLS:")[-1].split("\n")[0]
                if "REQUIRED_SKILLS:" in combined
                else ""
            )
            req_skills = [s.strip() for s in req_section.split(",") if s.strip()]
            if not req_skills:
                req_skills = ["Python", "FastAPI", "PostgreSQL"]
            resume_body = (
                combined.split("CANDIDATE_CONTEXT:")[-1]
                if "CANDIDATE_CONTEXT:" in combined
                else combined
            )
            matched = [s for s in req_skills if s.lower() in resume_body.lower()]
            missing = [s for s in req_skills if s not in matched]
            ratio = len(matched) / max(1, len(req_skills))
            score = round(45.0 + ratio * 50.0, 1)
            rec = (
                "STRONG_MATCH"
                if score >= 82
                else "GOOD_MATCH"
                if score >= 68
                else "PARTIAL_MATCH"
                if score >= 50
                else "WEAK_MATCH"
            )
            quote = resume_body.strip()[:180] or "Candidate resume evidence."
            return ScreeningOutput(
                overall_score=score,
                recommendation=rec,
                matched_skills=matched,
                missing_skills=missing,
                strengths=[
                    f"Demonstrated experience with {', '.join(matched) or 'core engineering'}"
                ],
                gaps=[f"Limited explicit evidence for {', '.join(missing)}"] if missing else [],
                citations=[
                    EvidenceCitation(
                        chunk_id="chunk-1",
                        quote=quote,
                        page_num=1,
                        relevance_note="Matched against job requirements",
                    )
                ],
                summary=f"Automated screening matched {len(matched)}/{len(req_skills)} target skills.",
            )  # type: ignore[return-value]

        if response_schema is InterviewPlanOutput:
            return InterviewPlanOutput(
                focus_areas=[
                    "Backend Architecture",
                    "Database & RAG",
                    "Problem Solving",
                    "Team Ownership",
                ],
                questions=[
                    PlannedQuestion(
                        question="Walk me through a scalable API or data pipeline you built and how you ensured reliability.",
                        category="TECHNICAL",
                        target_skill="System Design",
                        rationale="Validates practical architecture depth.",
                    ),
                    PlannedQuestion(
                        question="How do you isolate tenant data in a multi-tenant SaaS database and vector store?",
                        category="TECHNICAL",
                        target_skill="Multi-Tenancy",
                        rationale="Checks core platform security understanding.",
                    ),
                    PlannedQuestion(
                        question="Tell me about a time you disagreed on a technical trade-off (STAR format). How did you resolve it?",
                        category="BEHAVIORAL",
                        target_skill="Collaboration",
                        rationale="Evaluates structured communication and ownership.",
                    ),
                    PlannedQuestion(
                        question="Suppose an LLM screening job times out on large PDFs in production. How would you redesign it?",
                        category="SITUATIONAL",
                        target_skill="Async Reliability",
                        rationale="Tests async queue and production resilience thinking.",
                    ),
                ],
            )  # type: ignore[return-value]

        if response_schema is CommunicationAnalysisOutput:
            return CommunicationAnalysisOutput(
                clarity_score=84.0,
                structure_score=81.0,
                technical_precision_score=83.0,
                strengths=["Clear explanation of trade-offs", "Structured problem decomposition"],
                improvements=[
                    "Include concrete latency or throughput metrics when describing impact"
                ],
                evidence_quotes=[
                    "Candidate clearly articulated architecture decisions in transcript."
                ],
            )  # type: ignore[return-value]

        if response_schema is CodingReviewOutput:
            pass_match = re.search(r"PASSED_TESTS:\s*(\d+)/(\d+)", combined)
            passed, total = (
                (int(pass_match.group(1)), int(pass_match.group(2))) if pass_match else (1, 1)
            )
            quality = round(50.0 + (passed / max(1, total)) * 45.0, 1)
            return CodingReviewOutput(
                code_quality_score=quality,
                time_complexity="O(n)",
                space_complexity="O(n)",
                edge_case_handling="Handles standard and empty inputs cleanly"
                if passed == total
                else "Some edge cases failed",
                strengths=["Readable naming and modular structure"],
                improvements=["Add boundary validation for unexpected inputs"]
                if passed < total
                else ["Consider further memory optimization"],
            )  # type: ignore[return-value]

        if response_schema is FinalReportOutput:
            return FinalReportOutput(
                overall_score=83.5,
                hiring_recommendation="HIRE",
                technical_score=85.0,
                communication_score=82.0,
                coding_score=83.0,
                executive_summary="Candidate demonstrated solid backend/AI fundamentals, clear transcript communication, and passing coding performance.",
                evidence_highlights=[
                    "Matched core role skills in resume screening",
                    "Provided structured answers without repeating canned definitions",
                ],
                risks_and_gaps=[
                    "Validate deeper production scaling metrics during final human panel"
                ],
            )  # type: ignore[return-value]

        return response_schema.model_validate({})

    async def stream_text(
        self,
        messages: list[LLMMessage],
        temperature: float = 0.3,
    ) -> AsyncIterator[str]:
        resp = await self.generate_text(messages, temperature=temperature)
        words = resp.text.split(" ")
        for idx, word in enumerate(words):
            yield word + (" " if idx < len(words) - 1 else "")

    async def embed(self, text: str, dim: int = 768) -> EmbeddingResponse:
        return EmbeddingResponse(
            vector=_deterministic_embedding(text, dim=dim),
            model="mock-embedding-v1",
            provider=self.provider_name,
        )

    async def embed_batch(self, texts: list[str], dim: int = 768) -> list[EmbeddingResponse]:
        return [await self.embed(t, dim=dim) for t in texts]
