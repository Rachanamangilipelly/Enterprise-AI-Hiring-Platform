"""Tenant-isolated RAG vector store supporting pgvector (Postgres) and SQLite cosine search."""

import math
import re
from dataclasses import dataclass

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.base import BaseLLMProvider
from app.ai.rag.chunker import TextChunk
from app.core.config import get_settings
from app.modules.candidates.models import DocumentChunk


@dataclass
class RetrievedChunk:
    """Ranked vector search hit returned by TenantVectorStore."""

    chunk_id: str
    source_type: str
    source_id: str
    page_num: int
    section_name: str
    content: str
    score: float


def cosine_similarity(a: list[float], b: list[float]) -> float:
    """Compute cosine similarity between two equal-length vectors."""
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=False))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


def _keyword_overlap_score(query: str, content: str) -> float:
    q_tokens = set(re.findall(r"[a-z0-9_+#.]{2,}", query.lower()))
    if not q_tokens:
        return 0.0
    c_tokens = set(re.findall(r"[a-z0-9_+#.]{2,}", content.lower()))
    return len(q_tokens & c_tokens) / len(q_tokens)


class TenantVectorStore:
    """Indexes and retrieves DocumentChunks strictly partitioned by company_id."""

    def __init__(self, llm: BaseLLMProvider) -> None:
        self.llm = llm
        self.dim = get_settings().embedding_dim

    async def index_chunks(
        self,
        db: AsyncSession,
        *,
        company_id: str,
        source_type: str,
        source_id: str,
        chunks: list[TextChunk],
        replace_existing: bool = True,
    ) -> list[DocumentChunk]:
        """Embed and store chunks under strict company_id isolation."""
        if replace_existing:
            await db.execute(
                delete(DocumentChunk).where(
                    DocumentChunk.company_id == company_id,
                    DocumentChunk.source_type == source_type,
                    DocumentChunk.source_id == source_id,
                )
            )
        if not chunks:
            await db.flush()
            return []

        embeddings = await self.llm.embed_batch([c.content for c in chunks], dim=self.dim)
        rows: list[DocumentChunk] = []
        for chunk, emb in zip(chunks, embeddings, strict=True):
            row = DocumentChunk(
                company_id=company_id,
                source_type=source_type,
                source_id=source_id,
                chunk_index=chunk.chunk_index,
                page_num=chunk.page_num,
                section_name=chunk.section_name,
                content=chunk.content,
                embedding=emb.vector,
            )
            db.add(row)
            rows.append(row)
        await db.flush()
        return rows

    async def search(
        self,
        db: AsyncSession,
        *,
        company_id: str,
        query: str,
        top_k: int = 5,
        source_type: str | None = None,
        source_id: str | None = None,
    ) -> list[RetrievedChunk]:
        """Retrieve top-K chunks strictly filtered by company_id using hybrid cosine + keyword rank."""
        q_emb = await self.llm.embed(query, dim=self.dim)
        stmt = select(DocumentChunk).where(DocumentChunk.company_id == company_id)
        if source_type is not None:
            stmt = stmt.where(DocumentChunk.source_type == source_type)
        if source_id is not None:
            stmt = stmt.where(DocumentChunk.source_id == source_id)

        result = await db.execute(stmt)
        rows = result.scalars().all()

        scored: list[RetrievedChunk] = []
        for row in rows:
            vec_sim = cosine_similarity(q_emb.vector, list(row.embedding))
            kw_sim = _keyword_overlap_score(query, row.content)
            hybrid_score = round(0.7 * vec_sim + 0.3 * kw_sim, 4)
            scored.append(
                RetrievedChunk(
                    chunk_id=row.id,
                    source_type=row.source_type,
                    source_id=row.source_id,
                    page_num=row.page_num,
                    section_name=row.section_name,
                    content=row.content,
                    score=hybrid_score,
                )
            )

        scored.sort(key=lambda item: item.score, reverse=True)
        return scored[:top_k]


def evaluate_rag_retrieval(
    retrieved: list[RetrievedChunk], expected_keywords: list[str]
) -> dict[str, float]:
    """Compute lightweight retrieval recall & context relevance metrics for golden evals."""
    if not expected_keywords:
        return {"keyword_recall": 1.0, "avg_top_score": 1.0}
    combined = " ".join(c.content.lower() for c in retrieved)
    hits = sum(1 for kw in expected_keywords if kw.lower() in combined)
    avg_score = sum(c.score for c in retrieved) / max(1, len(retrieved))
    return {
        "keyword_recall": round(hits / len(expected_keywords), 3),
        "avg_top_score": round(avg_score, 3),
    }
