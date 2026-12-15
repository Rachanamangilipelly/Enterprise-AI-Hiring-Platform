"""Unit tests for LLM Gateway, RAG chunking/evals, LangGraph agent, and Judge0 fallback."""

import pytest

from app.ai.adapters.mock_provider import MockLLMProvider
from app.ai.base import LLMMessage, ScreeningOutput
from app.ai.langgraph.interview_agent import build_interview_graph
from app.ai.rag.chunker import chunk_plain_text
from app.ai.rag.vector_store import RetrievedChunk, evaluate_rag_retrieval
from app.modules.assessments.judge0 import Judge0Client


@pytest.mark.asyncio
async def test_mock_llm_provider_contract() -> None:
    llm = MockLLMProvider()
    text_resp = await llm.generate_text(
        [LLMMessage(role="user", content="First turn introduce yourself")]
    )
    assert "AI Technical Interviewer" in text_resp.text
    assert text_resp.provider == "mock"

    screen = await llm.generate_structured(
        [
            LLMMessage(
                role="user",
                content="REQUIRED_SKILLS: Python, FastAPI, PostgreSQL\nCANDIDATE_CONTEXT: Built FastAPI APIs with Python and PostgreSQL.",
            )
        ],
        ScreeningOutput,
    )
    assert screen.overall_score >= 80.0
    assert screen.recommendation == "STRONG_MATCH"
    assert "Python" in screen.matched_skills

    emb = await llm.embed("Python FastAPI RAG")
    assert len(emb.vector) == 768


def test_section_aware_chunking_and_rag_eval() -> None:
    sample = "Summary\nSenior Python Engineer\n\nSkills\nPython, FastAPI, pgvector, Docker\n\nExperience\nBuilt multi-tenant SaaS."
    chunks = chunk_plain_text(sample, max_chars=80, overlap_chars=15)
    assert len(chunks) >= 2
    assert any(c.section_name == "skills" for c in chunks)

    hits = [
        RetrievedChunk(
            chunk_id="c1",
            source_type="RESUME",
            source_id="r1",
            page_num=1,
            section_name="skills",
            content="Python, FastAPI, pgvector, Docker",
            score=0.91,
        )
    ]
    metrics = evaluate_rag_retrieval(hits, ["Python", "pgvector"])
    assert metrics["keyword_recall"] == 1.0


@pytest.mark.asyncio
async def test_langgraph_interview_no_repeat_and_followup() -> None:
    llm = MockLLMProvider()
    graph = build_interview_graph(llm)

    # Opening turn
    s1 = await graph.ainvoke(
        {
            "interview_id": "i1",
            "company_id": "c1",
            "job_title": "AI Engineer",
            "candidate_name": "Asha",
            "resume_context": "Python FastAPI",
            "planned_questions": [
                {"question": "Explain RAG chunking trade-offs.", "category": "TECHNICAL"},
                {"question": "Describe a conflict resolution (STAR).", "category": "BEHAVIORAL"},
            ],
            "asked_questions": [],
            "transcript": [],
            "latest_candidate_message": "",
        }
    )
    assert s1["question_type"] == "INTRO"
    assert len(s1["asked_questions"]) == 1

    # Short candidate answer triggers FOLLOW_UP without advancing planned questions
    s2 = await graph.ainvoke(
        {
            "interview_id": "i1",
            "company_id": "c1",
            "job_title": "AI Engineer",
            "candidate_name": "Asha",
            "planned_questions": [
                {"question": "Explain RAG chunking trade-offs.", "category": "TECHNICAL"},
            ],
            "asked_questions": s1["asked_questions"],
            "transcript": [{"speaker": "AI", "content": s1["ai_reply"], "question_type": "INTRO"}],
            "latest_candidate_message": "I built an API.",
        }
    )
    assert s2["question_type"] == "FOLLOW_UP"

    # Substantive answer advances to unasked planned question and records it
    s3 = await graph.ainvoke(
        {
            "interview_id": "i1",
            "company_id": "c1",
            "job_title": "AI Engineer",
            "candidate_name": "Asha",
            "planned_questions": [
                {"question": "Explain RAG chunking trade-offs.", "category": "TECHNICAL"},
            ],
            "asked_questions": s2["asked_questions"],
            "transcript": [
                {"speaker": "AI", "content": s2["ai_reply"], "question_type": "FOLLOW_UP"}
            ],
            "latest_candidate_message": (
                "We reduced p95 latency from 900ms to 180ms by moving PDF parsing to Redis workers "
                "and tuning HNSW indexes on PostgreSQL pgvector."
            ),
        }
    )
    assert "Explain RAG chunking trade-offs." in s3["ai_reply"]
    assert "Explain RAG chunking trade-offs." in s3["asked_questions"]


@pytest.mark.asyncio
async def test_judge0_offline_static_validation() -> None:
    client = Judge0Client()
    valid = await client.execute_test_cases(
        language="python",
        source_code="def two_sum(nums, target):\n    return [0, 1]\n",
        test_cases=[{"stdin": "1", "expected_stdout": "[0, 1]", "is_hidden": False}],
    )
    assert valid["passed"] == 1
    assert valid["engine"] == "sandbox_offline_static"

    invalid = await client.execute_test_cases(
        language="python",
        source_code="def broken(:\n  pass",
        test_cases=[{"stdin": "1", "expected_stdout": "[0, 1]", "is_hidden": False}],
    )
    assert invalid["passed"] == 0
    assert "SyntaxError" in invalid["cases"][0]["stderr"]
