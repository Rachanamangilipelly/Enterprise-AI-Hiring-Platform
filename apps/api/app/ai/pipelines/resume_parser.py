"""Structured resume profile extraction pipeline."""

from app.ai.base import BaseLLMProvider, LLMMessage, ParsedResumeProfile


async def parse_resume_profile(llm: BaseLLMProvider, raw_text: str) -> ParsedResumeProfile:
    """Extract structured skills, experience, and education from resume text."""
    return await llm.generate_structured(
        messages=[
            LLMMessage(
                role="system",
                content=(
                    "Extract a structured candidate profile strictly from the provided resume text. "
                    "Do not invent skills or experience not present in the text."
                ),
            ),
            LLMMessage(role="user", content=raw_text[:12000]),
        ],
        response_schema=ParsedResumeProfile,
    )
