"""Prompt-versioned structured LLM pipelines adhering to BaseLLMProvider."""

from app.ai.base import (
    BaseLLMProvider,
    CodingReviewOutput,
    CommunicationAnalysisOutput,
    EvidenceCitation,
    FinalReportOutput,
    InterviewPlanOutput,
    LLMMessage,
    ParsedResumeProfile,
    ScreeningOutput,
)
from app.ai.rag.vector_store import RetrievedChunk

PROMPT_VERSION = "v1.0"


async def parse_resume_profile(llm: BaseLLMProvider, raw_text: str) -> ParsedResumeProfile:
    """Extract a normalized JSON resume profile from raw resume text."""
    messages = [
        LLMMessage(
            role="system",
            content=(
                "You are an expert technical resume parser. Extract factual skills, experience, "
                "education, and contact metadata strictly from the provided resume text."
            ),
        ),
        LLMMessage(role="user", content=raw_text[:12000]),
    ]
    return await llm.generate_structured(messages, ParsedResumeProfile, temperature=0.1)


async def screen_resume_against_job(
    llm: BaseLLMProvider,
    *,
    job_title: str,
    required_skills: list[str],
    job_description: str,
    retrieved_chunks: list[RetrievedChunk],
    fallback_resume_text: str = "",
) -> ScreeningOutput:
    """Run explainable RAG-grounded resume screening against a job rubric."""
    skills_line = ", ".join(required_skills) if required_skills else "Python, FastAPI, SQL"
    if retrieved_chunks:
        context_block = "\n\n".join(
            f"[Chunk {c.chunk_id} | page={c.page_num} | section={c.section_name}]\n{c.content}"
            for c in retrieved_chunks
        )
    else:
        context_block = f"[Chunk chunk-1 | page=1 | section=general]\n{fallback_resume_text[:3000]}"

    messages = [
        LLMMessage(
            role="system",
            content=(
                "You are an ethical, explainable AI hiring screener. Evaluate candidate fit strictly "
                "from the provided resume chunks. Cite concrete evidence quotes. Never infer "
                "demographics, age, gender, or protected attributes."
            ),
        ),
        LLMMessage(
            role="user",
            content=(
                f"JOB_TITLE: {job_title}\n"
                f"REQUIRED_SKILLS: {skills_line}\n"
                f"JOB_DESCRIPTION: {job_description[:2000]}\n\n"
                f"CANDIDATE_CONTEXT:\n{context_block}"
            ),
        ),
    ]
    result = await llm.generate_structured(messages, ScreeningOutput, temperature=0.1)

    # Ensure citations reference actual retrieved chunk IDs & page numbers when available
    if retrieved_chunks and result.citations:
        patched: list[EvidenceCitation] = []
        for idx, citation in enumerate(result.citations):
            target = retrieved_chunks[min(idx, len(retrieved_chunks) - 1)]
            patched.append(
                EvidenceCitation(
                    chunk_id=target.chunk_id,
                    quote=citation.quote or target.content[:180],
                    page_num=target.page_num,
                    relevance_note=citation.relevance_note or f"Section: {target.section_name}",
                )
            )
        result.citations = patched
    elif retrieved_chunks and not result.citations:
        top = retrieved_chunks[0]
        result.citations = [
            EvidenceCitation(
                chunk_id=top.chunk_id,
                quote=top.content[:180],
                page_num=top.page_num,
                relevance_note=f"Matched in {top.section_name}",
            )
        ]
    return result


async def generate_interview_plan(
    llm: BaseLLMProvider,
    *,
    job_title: str,
    required_skills: list[str],
    screening_summary: str,
    question_bank_prompts: list[str] | None = None,
) -> InterviewPlanOutput:
    """Create a structured multi-round interview plan grounded in job requirements & gaps."""
    bank_text = "\n".join(f"- {q}" for q in (question_bank_prompts or [])[:8])
    messages = [
        LLMMessage(
            role="system",
            content=(
                "Design a fair, structured first-round technical and behavioral interview plan. "
                "Cover TECHNICAL, BEHAVIORAL (STAR), and SITUATIONAL questions."
            ),
        ),
        LLMMessage(
            role="user",
            content=(
                f"JOB_TITLE: {job_title}\n"
                f"REQUIRED_SKILLS: {', '.join(required_skills)}\n"
                f"SCREENING_SUMMARY: {screening_summary}\n"
                f"QUESTION_BANK_IDEAS:\n{bank_text}"
            ),
        ),
    ]
    return await llm.generate_structured(messages, InterviewPlanOutput, temperature=0.2)


async def analyze_communication(
    llm: BaseLLMProvider,
    *,
    transcript_text: str,
) -> CommunicationAnalysisOutput:
    """Evaluate communication clarity and structure from transcript text ONLY (zero biometric bias)."""
    messages = [
        LLMMessage(
            role="system",
            content=(
                "Analyze candidate communication strictly from the written interview transcript. "
                "Score clarity, structure, and technical precision. Never evaluate voice tone, "
                "accent, or appearance."
            ),
        ),
        LLMMessage(role="user", content=f"TRANSCRIPT:\n{transcript_text[:10000]}"),
    ]
    return await llm.generate_structured(messages, CommunicationAnalysisOutput, temperature=0.1)


async def review_coding_submission(
    llm: BaseLLMProvider,
    *,
    problem_title: str,
    language: str,
    source_code: str,
    passed_tests: int,
    total_tests: int,
) -> CodingReviewOutput:
    """Evaluate submitted code + Judge0 test results for Big-O complexity and quality."""
    messages = [
        LLMMessage(
            role="system",
            content=(
                "You are a senior software engineer reviewing a coding assessment. "
                "Assess algorithmic Big-O time/space complexity, edge cases, and code quality."
            ),
        ),
        LLMMessage(
            role="user",
            content=(
                f"PROBLEM: {problem_title}\n"
                f"LANGUAGE: {language}\n"
                f"PASSED_TESTS: {passed_tests}/{total_tests}\n"
                f"SOURCE_CODE:\n{source_code[:8000]}"
            ),
        ),
    ]
    return await llm.generate_structured(messages, CodingReviewOutput, temperature=0.1)


async def generate_final_report(
    llm: BaseLLMProvider,
    *,
    job_title: str,
    screening_summary: str,
    communication_summary: str,
    coding_summary: str,
    transcript_excerpt: str,
) -> FinalReportOutput:
    """Synthesize an explainable candidate scorecard for HR review and human override."""
    messages = [
        LLMMessage(
            role="system",
            content=(
                "Compile an objective, evidence-backed hiring recommendation report for HR review. "
                "Cite concrete strengths, risks, and gaps."
            ),
        ),
        LLMMessage(
            role="user",
            content=(
                f"JOB_TITLE: {job_title}\n"
                f"SCREENING: {screening_summary}\n"
                f"COMMUNICATION: {communication_summary}\n"
                f"CODING: {coding_summary}\n"
                f"TRANSCRIPT_EXCERPT:\n{transcript_excerpt[:6000]}"
            ),
        ),
    ]
    return await llm.generate_structured(messages, FinalReportOutput, temperature=0.1)
