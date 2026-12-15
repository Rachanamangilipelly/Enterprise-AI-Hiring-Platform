"""Security tests verifying multi-tenant isolation, RBAC, JWT auth, and upload guards."""

import httpx
import pytest

from tests.conftest import build_minimal_pdf


async def _register_company(
    client: httpx.AsyncClient, name: str, slug: str, email: str
) -> dict[str, str]:
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "company_name": name,
            "company_slug": slug,
            "full_name": f"{name} Admin",
            "email": email,
            "password": "SecurePassword123!",
        },
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    return {"token": data["access_token"], "company_id": data["user"]["company_id"]}


@pytest.mark.asyncio
async def test_cross_tenant_isolation_enforced(api_client: httpx.AsyncClient) -> None:
    tenant_a = await _register_company(api_client, "Tenant Alpha", "tenant-alpha", "a@alpha.io")
    tenant_b = await _register_company(api_client, "Tenant Beta", "tenant-beta", "b@beta.io")
    h_a = {"Authorization": f"Bearer {tenant_a['token']}"}
    h_b = {"Authorization": f"Bearer {tenant_b['token']}"}

    # Tenant A creates Job, Candidate, Resume, and Application
    job_a = (
        await api_client.post(
            "/api/v1/jobs",
            headers=h_a,
            json={
                "title": "Alpha Secret ML Role",
                "description": "Confidential internal ML platform role using Python and pgvector.",
                "required_skills": ["Python", "pgvector"],
            },
        )
    ).json()

    cand_a = (
        await api_client.post(
            "/api/v1/candidates",
            headers=h_a,
            json={"full_name": "Alpha Candidate", "email": "cand@alpha.io", "consent_given": True},
        )
    ).json()

    await api_client.post(
        f"/api/v1/candidates/{cand_a['id']}/resumes",
        headers=h_a,
        files={
            "file": (
                "alpha.pdf",
                build_minimal_pdf("Alpha Secret Python pgvector"),
                "application/pdf",
            )
        },
    )

    # Tenant B MUST NOT see Tenant A's jobs, candidates, or RAG chunks
    b_jobs = (await api_client.get("/api/v1/jobs", headers=h_b)).json()
    assert b_jobs == []

    b_get_job = await api_client.get(f"/api/v1/jobs/{job_a['id']}", headers=h_b)
    assert b_get_job.status_code == 404

    b_cands = (await api_client.get("/api/v1/candidates", headers=h_b)).json()
    assert b_cands == []

    b_rag = (
        await api_client.post(
            "/api/v1/candidates/rag/search",
            headers=h_b,
            json={"query": "Alpha Secret Python pgvector", "top_k": 5},
        )
    ).json()
    assert b_rag == []


@pytest.mark.asyncio
async def test_rbac_and_pdf_magic_byte_guards(api_client: httpx.AsyncClient) -> None:
    tenant = await _register_company(api_client, "Guard Corp", "guard-corp", "admin@guard.io")
    h_admin = {"Authorization": f"Bearer {tenant['token']}"}

    # Register Candidate user under guard-corp
    cand_reg = await api_client.post(
        "/api/v1/auth/register-candidate",
        json={
            "company_slug": "guard-corp",
            "full_name": "Candidate One",
            "email": "cand1@guard.io",
            "password": "CandidatePassword123!",
        },
    )
    assert cand_reg.status_code == 201
    h_cand = {"Authorization": f"Bearer {cand_reg.json()['access_token']}"}

    # Candidate MUST receive 403 when trying to create jobs or view company audit logs
    forb_job = await api_client.post(
        "/api/v1/jobs",
        headers=h_cand,
        json={
            "title": "Unauthorized Job",
            "description": "Should be blocked by RBAC guard for candidate role.",
            "required_skills": ["Python"],
        },
    )
    assert forb_job.status_code == 403

    forb_audit = await api_client.get("/api/v1/companies/current/audit-logs", headers=h_cand)
    assert forb_audit.status_code == 403

    # Create candidate profile and attempt malicious non-PDF upload disguised as .pdf
    me_cand = (await api_client.post("/api/v1/candidates/me", headers=h_cand)).json()
    fake_pdf = await api_client.post(
        f"/api/v1/candidates/{me_cand['id']}/resumes",
        headers=h_cand,
        files={"file": ("malware.pdf", b"MZ\x90\x00ThisIsAnExeNotAPdf", "application/pdf")},
    )
    assert fake_pdf.status_code == 400
    assert "PDF header" in fake_pdf.json()["detail"]

    # Forged JWT must fail with 401
    bad_auth = await api_client.get(
        "/api/v1/auth/me", headers={"Authorization": "Bearer forged.jwt.token"}
    )
    assert bad_auth.status_code == 401

    # Mixed-case Company Workspace ID is accepted and normalized, while weak passwords are rejected
    weak_pw = await api_client.post(
        "/api/v1/auth/register",
        json={
            "company_name": "MixedCase Corp",
            "company_slug": "MixedCase-HR",
            "full_name": "Admin User",
            "email": "admin@mixedcase.io",
            "password": "lowercaseonly",
        },
    )
    assert weak_pw.status_code == 422

    mixed_ok = await api_client.post(
        "/api/v1/auth/register",
        json={
            "company_name": "MixedCase Corp",
            "company_slug": "MixedCase-HR",
            "full_name": "Admin User",
            "email": "admin@mixedcase.io",
            "password": "RealUserPass123",
        },
    )
    assert mixed_ok.status_code == 201

    # Admin still sees audit logs cleanly
    logs = await api_client.get("/api/v1/companies/current/audit-logs", headers=h_admin)
    assert logs.status_code == 200
    assert len(logs.json()) >= 1
