"""Explainable RAG-grounded AI resume screening pipeline."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.base import BaseLLMProvider, EvidenceCitation, LLMMessage, ScreeningOutput
from app.ai.rag.pipeline import RAGPipeline


async def screen_resume_with_rag(
    db: AsyncSession,
    llm: BaseLLMProvider,
    company_id: str,
    resume_id: str,
    job_title: str,
    job_description: str,
    required_skills: list[str],
    fallback_resume_text: str = "",
) -> ScreeningOutput:
    """Retrieve candidate resume chunks for the job and produce a cited ScreeningOutput."""
    rag = RAGPipeline(llm)
    query = f"{job_title} {' '.join(required_skills)} {job_description[:400]}"
    chunks = await rag.retrieve(
        db=db,
        company_id=company_id,
        query=query,
        top_k=5,
        source_type="resume",
        source_id=resume_id,
    )

    if chunks:
        context_block = "\n\n".join(
            f"[Chunk {c.chunk_id} | Page {c.page_num} | {c.section}]\n{c.content}" for c in chunks
        )
    else:
        context_block = fallback_resume_text[:4000]

    prompt = (
        f"JOB_TITLE: {job_title}\n"
        f"REQUIRED_SKILLS: {', '.join(required_skills)}\n"
        f"JOB_DESCRIPTION:\n{job_description[:1500]}\n\n"
        f"CANDIDATE_CONTEXT:\n{context_block}"
    )

    result = await llm.generate_structured(
        messages=[
            LLMMessage(
                role="system",
                content=(
                    "Evaluate candidate fit objectively using ONLY supplied candidate chunks. "
                    "Cite exact quotes from chunks. Never infer protected attributes."
                ),
            ),
            LLMMessage(role="user", content=prompt),
        ],
        response_schema=ScreeningOutput,
    )

    if chunks and not result.citations:
        result.citations = [
            EvidenceCitation(
                chunk_id=chunks[0].chunk_id,
                quote=chunks[0].content[:200],
                page_num=chunks[0].page_num,
                relevance_note=f"Top semantic match (score={chunks[0].score})",
            )
        ]
    elif chunks:
        result.citations[0].chunk_id = chunks[0].chunk_id
        result.citations[0].page_num = chunks[0].page_num

    return result
