"""FastMCP server exposing read-only tenant-scoped hiring tools for AI agents."""

from typing import Any

try:
    from mcp.server.mcpserver import MCPServer as _MCPServerClass
except ImportError:  # pragma: no cover - mcp v1 fallback
    from mcp.server.fastmcp import FastMCP as _MCPServerClass  # type: ignore[no-redef]
from sqlalchemy import select

from app.ai.factory import get_llm_provider
from app.ai.rag.vector_store import TenantVectorStore
from app.core.database import get_session_factory
from app.modules.interviews.models import InterviewTurn
from app.modules.jobs.models import Job, QuestionBankItem

mcp_server = _MCPServerClass("ai-hiring-platform-mcp")


@mcp_server.tool()
async def search_candidate_chunks(
    company_id: str, query: str, top_k: int = 5
) -> list[dict[str, Any]]:
    """Search RAG document chunks strictly scoped to company_id."""
    factory = get_session_factory()
    store = TenantVectorStore(get_llm_provider())
    async with factory() as db:
        hits = await store.search(db, company_id=company_id, query=query, top_k=top_k)
        return [
            {
                "chunk_id": h.chunk_id,
                "source_type": h.source_type,
                "source_id": h.source_id,
                "page_num": h.page_num,
                "section_name": h.section_name,
                "score": h.score,
                "content": h.content,
            }
            for h in hits
        ]


@mcp_server.tool()
async def get_job_rubric(company_id: str, job_id: str) -> dict[str, Any]:
    """Retrieve job title, required skills, and scoring rubric strictly scoped to company_id."""
    factory = get_session_factory()
    async with factory() as db:
        stmt = select(Job).where(Job.company_id == company_id, Job.id == job_id)
        job = (await db.execute(stmt)).scalar_one_or_none()
        if job is None:
            return {"error": "Job not found in tenant"}
        return {
            "job_id": job.id,
            "title": job.title,
            "required_skills": job.required_skills,
            "rubric": job.rubric,
            "status": job.status,
        }


@mcp_server.tool()
async def list_question_bank(company_id: str, skill: str = "") -> list[dict[str, Any]]:
    """List tenant-curated interview questions optionally filtered by skill."""
    factory = get_session_factory()
    async with factory() as db:
        stmt = select(QuestionBankItem).where(QuestionBankItem.company_id == company_id)
        if skill.strip():
            stmt = stmt.where(QuestionBankItem.skill.ilike(f"%{skill.strip()}%"))
        items = (await db.execute(stmt)).scalars().all()
        return [
            {
                "id": item.id,
                "category": item.category,
                "skill": item.skill,
                "difficulty": item.difficulty,
                "question_text": item.question_text,
            }
            for item in items
        ]


@mcp_server.tool()
async def get_interview_transcript(company_id: str, interview_id: str) -> list[dict[str, Any]]:
    """Retrieve ordered interview transcript turns strictly scoped to company_id."""
    factory = get_session_factory()
    async with factory() as db:
        stmt = (
            select(InterviewTurn)
            .where(
                InterviewTurn.company_id == company_id, InterviewTurn.interview_id == interview_id
            )
            .order_by(InterviewTurn.turn_index.asc())
        )
        turns = (await db.execute(stmt)).scalars().all()
        return [
            {
                "turn_index": t.turn_index,
                "speaker": t.speaker,
                "question_type": t.question_type,
                "content": t.content,
            }
            for t in turns
        ]
