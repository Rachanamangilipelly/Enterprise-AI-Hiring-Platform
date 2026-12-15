"""End-to-end integration tests covering the complete 10-module hiring workflow."""

import httpx
import pytest

from tests.conftest import build_minimal_pdf


@pytest.mark.asyncio
async def test_full_hiring_lifecycle(api_client: httpx.AsyncClient) -> None:
    # 1. Health check
    health = await api_client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    # 2. Register Tenant Company + Admin
    reg = await api_client.post(
        "/api/v1/auth/register",
        json={
            "company_name": "Acme Cloud AI",
            "company_slug": "acme-cloud",
            "full_name": "Priya Admin",
            "email": "priya@acme.io",
            "password": "StrongPassword123!",
        },
    )
    assert reg.status_code == 201, reg.text
    admin_token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {admin_token}"}

    # 3. Create Job + Question Bank item
    job_resp = await api_client.post(
        "/api/v1/jobs",
        headers=headers,
        json={
            "title": "Senior AI Backend Engineer",
            "department": "Platform AI",
            "location": "Remote",
            "description": "Build multi-tenant FastAPI services, PostgreSQL pgvector RAG pipelines, and LangGraph agents.",
            "required_skills": ["Python", "FastAPI", "PostgreSQL", "pgvector"],
            "min_years_experience": 3.0,
        },
    )
    assert job_resp.status_code == 201, job_resp.text
    job_id = job_resp.json()["id"]

    qb = await api_client.post(
        "/api/v1/jobs/question-bank",
        headers=headers,
        json={
            "category": "TECHNICAL",
            "skill": "pgvector",
            "difficulty": "MEDIUM",
            "question_text": "How do you enforce multi-tenant isolation in pgvector similarity search?",
            "expected_signals": ["WHERE company_id filter", "JWT tenant claim"],
        },
    )
    assert qb.status_code == 201

    # 4. Create Candidate + Upload valid PDF Resume
    cand_resp = await api_client.post(
        "/api/v1/candidates",
        headers=headers,
        json={
            "full_name": "Arjun Rao",
            "email": "arjun@candidate.dev",
            "phone": "+91-9000012345",
            "consent_given": True,
        },
    )
    assert cand_resp.status_code == 201
    cand_id = cand_resp.json()["id"]

    pdf_bytes = build_minimal_pdf(
        "Arjun Rao Senior Python FastAPI PostgreSQL pgvector Docker LangGraph Engineer arjun@candidate.dev"
    )
    res_resp = await api_client.post(
        f"/api/v1/candidates/{cand_id}/resumes",
        headers=headers,
        files={"file": ("arjun_resume.pdf", pdf_bytes, "application/pdf")},
    )
    assert res_resp.status_code == 201, res_resp.text
    resume_data = res_resp.json()
    assert resume_data["chunk_count"] >= 1
    assert "Python" in resume_data["parsed_profile"]["skills"]

    # 5. Apply + Run RAG-grounded AI Screening
    app_resp = await api_client.post(
        "/api/v1/applications",
        headers=headers,
        json={"job_id": job_id, "candidate_id": cand_id, "resume_id": resume_data["id"]},
    )
    assert app_resp.status_code == 201
    app_id = app_resp.json()["id"]

    screen_resp = await api_client.post(
        f"/api/v1/applications/{app_id}/screen",
        headers=headers,
    )
    assert screen_resp.status_code == 200, screen_resp.text
    screen_data = screen_resp.json()
    assert screen_data["overall_score"] >= 80.0
    assert len(screen_data["citations"]) >= 1

    # 6. Schedule Interview + Export .ics + LiveKit token + Start & Conduct Turns
    sched_resp = await api_client.post(
        "/api/v1/interviews",
        headers=headers,
        json={"application_id": app_id, "mode": "TEXT", "timezone": "Asia/Kolkata"},
    )
    assert sched_resp.status_code == 201
    interview_id = sched_resp.json()["id"]

    ics_resp = await api_client.get(f"/api/v1/interviews/{interview_id}/ics", headers=headers)
    assert ics_resp.status_code == 200
    assert "BEGIN:VCALENDAR" in ics_resp.text

    lk_resp = await api_client.get(
        f"/api/v1/interviews/{interview_id}/livekit-token", headers=headers
    )
    assert lk_resp.status_code == 200
    assert lk_resp.json()["room_name"] == f"interview-{interview_id}"

    start_resp = await api_client.post(f"/api/v1/interviews/{interview_id}/start", headers=headers)
    assert start_resp.status_code == 200
    assert len(start_resp.json()["turns"]) == 1

    turn_resp = await api_client.post(
        f"/api/v1/interviews/{interview_id}/turns",
        headers=headers,
        json={
            "content": (
                "I architected a multi-tenant FastAPI and PostgreSQL pgvector platform handling "
                "50k resumes with strict company_id filtering and Redis async workers."
            )
        },
    )
    assert turn_resp.status_code == 200
    assert turn_resp.json()["ai_turn"]["speaker"] == "AI"

    # 7. Coding Assessment Challenge & Submission
    ch_resp = await api_client.get("/api/v1/assessments/challenges", headers=headers)
    assert ch_resp.status_code == 200
    challenge_id = ch_resp.json()[0]["id"]

    sub_resp = await api_client.post(
        "/api/v1/assessments/submit",
        headers=headers,
        json={
            "challenge_id": challenge_id,
            "interview_id": interview_id,
            "application_id": app_id,
            "language": "python",
            "source_code": (
                "def two_sum(nums, target):\n"
                "    seen = {}\n"
                "    for i, x in enumerate(nums):\n"
                "        if target - x in seen:\n"
                "            return [seen[target - x], i]\n"
                "        seen[x] = i\n"
                "    return []\n"
            ),
        },
    )
    assert sub_resp.status_code == 201, sub_resp.text
    assert sub_resp.json()["passed_tests"] == sub_resp.json()["total_tests"]
    assert sub_resp.json()["ai_review"]["time_complexity"] == "O(n)"

    # 8. Complete Interview + Generate Report + HR Human Override + Analytics
    await api_client.post(f"/api/v1/interviews/{interview_id}/complete", headers=headers)

    rep_resp = await api_client.post(
        f"/api/v1/reports/interviews/{interview_id}/generate", headers=headers
    )
    assert rep_resp.status_code == 201, rep_resp.text
    report_id = rep_resp.json()["id"]
    assert rep_resp.json()["overall_score"] > 0

    ov_resp = await api_client.patch(
        f"/api/v1/reports/{report_id}/override",
        headers=headers,
        json={
            "override_recommendation": "STRONG_HIRE",
            "hr_notes": "Panel verified system design depth and clean Python coding.",
        },
    )
    assert ov_resp.status_code == 200
    assert ov_resp.json()["human_overridden"] is True
    assert ov_resp.json()["override_recommendation"] == "STRONG_HIRE"

    analytics = await api_client.get("/api/v1/reports/analytics/summary", headers=headers)
    assert analytics.status_code == 200
    assert analytics.json()["total_reports"] == 1

    metrics_resp = await api_client.get("/metrics")
    assert metrics_resp.status_code == 200
    assert "http_requests_total" in metrics_resp.text

    # 9. GDPR Hard Delete Candidate
    del_resp = await api_client.delete(f"/api/v1/candidates/{cand_id}", headers=headers)
    assert del_resp.status_code == 200
    assert del_resp.json()["status"] == "deleted"
