"""Interview planning, transcript communication analysis, and final report pipelines."""

from app.ai.base import (
    BaseLLMProvider,
    CommunicationAnalysisOutput,
    FinalReportOutput,
    InterviewPlanOutput,
    LLMMessage,
)


async def build_interview_plan(
    llm: BaseLLMProvider,
    job_title: str,
    required_skills: list[str],
    resume_summary: str,
    screening_gaps: list[str],
) -> InterviewPlanOutput:
    """Generate a structured technical/behavioral/situational interview plan."""
    prompt = (
        f"ROLE: {job_title}\n"
        f"REQUIRED_SKILLS: {', '.join(required_skills)}\n"
        f"RESUME_SUMMARY: {resume_summary[:1500]}\n"
        f"IDENTIFIED_GAPS: {', '.join(screening_gaps) or 'None flagged'}"
    )
    return await llm.generate_structured(
        messages=[
            LLMMessage(
                role="system",
                content=(
                    "Design a fair, structured first-round interview plan covering Technical, "
                    "Behavioral (STAR), and Situational questions tailored to the role and gaps."
                ),
            ),
            LLMMessage(role="user", content=prompt),
        ],
        response_schema=InterviewPlanOutput,
    )


async def analyze_communication_from_transcript(
    llm: BaseLLMProvider,
    transcript_turns: list[dict[str, str]],
) -> CommunicationAnalysisOutput:
    """Analyze clarity and structure strictly from text transcripts (zero biometric scoring)."""
    candidate_turns = [t for t in transcript_turns if t.get("speaker") == "CANDIDATE"]
    joined = "\n".join(f"- {t.get('content', '')}" for t in candidate_turns) or "No responses."
    return await llm.generate_structured(
        messages=[
            LLMMessage(
                role="system",
                content=(
                    "Evaluate communication clarity, structure, and technical precision strictly "
                    "from transcript text. Do NOT evaluate accent, tone, or personal traits."
                ),
            ),
            LLMMessage(role="user", content=f"CANDIDATE_TRANSCRIPT:\n{joined[:8000]}"),
        ],
        response_schema=CommunicationAnalysisOutput,
    )


async def synthesize_final_report(
    llm: BaseLLMProvider,
    job_title: str,
    screening_score: float | None,
    communication: CommunicationAnalysisOutput,
    coding_score: float | None,
    transcript_summary: str,
) -> FinalReportOutput:
    """Synthesize an explainable candidate scorecard for HR review & override."""
    prompt = (
        f"JOB_TITLE: {job_title}\n"
        f"SCREENING_SCORE: {screening_score if screening_score is not None else 'N/A'}\n"
        f"COMMUNICATION_CLARITY: {communication.clarity_score}\n"
        f"CODING_SCORE: {coding_score if coding_score is not None else 'N/A'}\n"
        f"TRANSCRIPT_EXCERPT:\n{transcript_summary[:3500]}"
    )
    return await llm.generate_structured(
        messages=[
            LLMMessage(
                role="system",
                content=(
                    "Produce an objective, evidence-backed hiring recommendation report. "
                    "Clearly list strengths, gaps, and evidence highlights for human HR decision."
                ),
            ),
            LLMMessage(role="user", content=prompt),
        ],
        response_schema=FinalReportOutput,
    )
