"""End-to-end 12-Step RAG Pipeline: ingestion, retrieval, grounded response, and evaluation."""

import re
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.base import BaseLLMProvider, LLMMessage
from app.ai.rag.chunker import chunk_pages
from app.ai.rag.extractor import extract_pdf_pages, extract_plain_text
from app.ai.rag.vector_store import RetrievedChunk, TenantVectorStore
from app.core.config import get_settings


@dataclass
class RAGEvalMetrics:
    """Lightweight RAG faithfulness & keyword recall evaluation."""

    retrieval_count: int
    context_keyword_recall: float
    faithfulness_score: float


class RAGPipeline:
    """Orchestrates document ingestion, tenant-isolated retrieval, and grounded generation."""

    def __init__(self, llm: BaseLLMProvider, store: TenantVectorStore | None = None) -> None:
        self.llm = llm
        self.store = store or TenantVectorStore()
        self.settings = get_settings()

    async def ingest_pdf(
        self,
        db: AsyncSession,
        company_id: str,
        source_type: str,
        source_id: str,
        pdf_bytes: bytes,
    ) -> int:
        """Extract, clean, chunk, embed, and store a PDF document."""
        pages = extract_pdf_pages(pdf_bytes)
        if not pages:
            return 0
        return await self._ingest_pages(db, company_id, source_type, source_id, pages)

    async def ingest_text(
        self,
        db: AsyncSession,
        company_id: str,
        source_type: str,
        source_id: str,
        text: str,
    ) -> int:
        """Extract, chunk, embed, and store plain text (e.g., Job Descriptions, Question Bank)."""
        pages = extract_plain_text(text)
        if not pages:
            return 0
        return await self._ingest_pages(db, company_id, source_type, source_id, pages)

    async def _ingest_pages(self, db, company_id, source_type, source_id, pages) -> int:
        chunks = chunk_pages(
            pages, company_id=company_id, source_type=source_type, source_id=source_id
        )
        if not chunks:
            return 0
        embeddings = await self.llm.embed_batch(
            [c.content for c in chunks], dim=self.settings.embedding_dim
        )
        items = [
            (c.page_num, c.section, c.content, emb.vector)
            for c, emb in zip(chunks, embeddings, strict=True)
        ]
        created = await self.store.replace_source_chunks(
            db=db,
            company_id=company_id,
            source_type=source_type,
            source_id=source_id,
            items=items,
        )
        return len(created)

    async def retrieve(
        self,
        db: AsyncSession,
        company_id: str,
        query: str,
        top_k: int = 5,
        source_type: str | None = None,
        source_id: str | None = None,
    ) -> list[RetrievedChunk]:
        """Embed query and retrieve top-K chunks strictly scoped to company_id."""
        q_emb = await self.llm.embed(query, dim=self.settings.embedding_dim)
        return await self.store.similarity_search(
            db=db,
            company_id=company_id,
            query_embedding=q_emb.vector,
            top_k=top_k,
            source_type=source_type,
            source_id=source_id,
        )

    async def answer_with_citations(
        self,
        db: AsyncSession,
        company_id: str,
        query: str,
        source_type: str | None = None,
        top_k: int = 5,
    ) -> tuple[str, list[RetrievedChunk]]:
        """Retrieve grounded chunks and generate a citation-backed answer."""
        chunks = await self.retrieve(
            db=db, company_id=company_id, query=query, top_k=top_k, source_type=source_type
        )
        context_block = (
            "\n\n".join(
                f"[Chunk {c.chunk_id} | {c.source_type} | Page {c.page_num}]\n{c.content}"
                for c in chunks
            )
            or "No matching chunks found for this company."
        )

        resp = await self.llm.generate_text(
            [
                LLMMessage(
                    role="system",
                    content=(
                        "Answer strictly using the retrieved context below. "
                        "Cite chunk IDs for every claim."
                    ),
                ),
                LLMMessage(role="user", content=f"QUERY: {query}\n\nCONTEXT:\n{context_block}"),
            ]
        )
        return resp.text, chunks

    @staticmethod
    def evaluate_rag(
        expected_keywords: list[str],
        retrieved_chunks: list[RetrievedChunk],
        answer_text: str,
    ) -> RAGEvalMetrics:
        """Compute deterministic recall and faithfulness metrics for RAG eval suites."""
        corpus = " ".join(c.content.lower() for c in retrieved_chunks)
        if expected_keywords:
            hits = sum(1 for kw in expected_keywords if kw.lower() in corpus)
            recall = round(hits / len(expected_keywords), 3)
        else:
            recall = 1.0

        answer_tokens = set(re.findall(r"[a-z0-9]{4,}", answer_text.lower()))
        corpus_tokens = set(re.findall(r"[a-z0-9]{4,}", corpus))
        if answer_tokens and corpus_tokens:
            overlap = len(answer_tokens & corpus_tokens) / len(answer_tokens)
            faithfulness = round(min(1.0, overlap * 1.4), 3)
        else:
            faithfulness = 0.0 if not corpus_tokens else 0.8

        return RAGEvalMetrics(
            retrieval_count=len(retrieved_chunks),
            context_keyword_recall=recall,
            faithfulness_score=faithfulness,
        )
