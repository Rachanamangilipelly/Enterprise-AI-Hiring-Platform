"""Integration tests for WebSocket real-time interview streaming, TTS barge-in, and MCP tools."""

import httpx
import pytest
from fastapi.testclient import TestClient

from app.ai.mcp.server import get_job_rubric, search_candidate_chunks
from app.main import create_app


@pytest.mark.asyncio
async def test_websocket_interview_and_mcp_tools(api_client: httpx.AsyncClient) -> None:
    # Register company, create job, candidate, application, and schedule interview
    reg = await api_client.post(
        "/api/v1/auth/register",
        json={
            "company_name": "LiveStream Corp",
            "company_slug": "livestream-corp",
            "full_name": "HR Lead",
            "email": "hr@livestream.io",
            "password": "StrongPassword123!",
        },
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    company_id = reg.json()["user"]["company_id"]
    headers = {"Authorization": f"Bearer {token}"}

    job = (
        await api_client.post(
            "/api/v1/jobs",
            headers=headers,
            json={
                "title": "Distributed Systems Engineer",
                "description": "Design resilient WebSockets, Redis queues, and PostgreSQL databases.",
                "required_skills": ["Python", "WebSockets", "Redis"],
            },
        )
    ).json()

    cand = (
        await api_client.post(
            "/api/v1/candidates",
            headers=headers,
            json={"full_name": "Maya Lin", "email": "maya@dev.io", "consent_given": True},
        )
    ).json()

    app_row = (
        await api_client.post(
            "/api/v1/applications",
            headers=headers,
            json={"job_id": job["id"], "candidate_id": cand["id"]},
        )
    ).json()

    interview = (
        await api_client.post(
            "/api/v1/interviews",
            headers=headers,
            json={"application_id": app_row["id"], "mode": "VOICE"},
        )
    ).json()

    # Test MCP Server tools scoped strictly to company_id
    rubric_res = await get_job_rubric(company_id=company_id, job_id=job["id"])
    assert rubric_res["title"] == "Distributed Systems Engineer"

    rag_hits = await search_candidate_chunks(
        company_id=company_id, query="WebSockets Redis", top_k=3
    )
    assert len(rag_hits) >= 1

    # Cross-tenant MCP call must return not found
    wrong_tenant = await get_job_rubric(company_id="other-tenant-id", job_id=job["id"])
    assert wrong_tenant == {"error": "Job not found in tenant"}

    # Test WebSocket real-time interview flow (session_ready -> audio_chunk -> tts_sentence -> barge_in)
    sync_client = TestClient(create_app())
    with sync_client.websocket_connect(f"/ws/interviews/{interview['id']}?token={token}") as ws:
        ready = ws.receive_json()
        assert ready["type"] == "session_ready"

        ws.send_json({"type": "barge_in"})
        cancelled = ws.receive_json()
        assert cancelled["type"] == "tts_cancelled"

        ws.send_json(
            {
                "type": "audio_chunk",
                "transcript_hint": "We scaled WebSockets using Redis pub/sub and partitioned PostgreSQL tenants.",
            }
        )
        stt = ws.receive_json()
        assert stt["type"] == "stt_transcript"

        events = []
        while True:
            ev = ws.receive_json()
            events.append(ev)
            if ev["type"] == "ai_done":
                break
        assert any(e["type"] == "tts_sentence" for e in events)
        assert events[-1]["ai_turn"]["speaker"] == "AI"
