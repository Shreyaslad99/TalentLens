import pytest
from httpx import AsyncClient

from app.core.config import settings


@pytest.mark.asyncio
async def test_privacy_marker_hidden_across_all_candidate_endpoints(async_client: AsyncClient, make_pdf):
    async_client.cookies.clear()
    resp = await async_client.post(
        "/api/auth/login",
        json={"identifier": settings.ADMIN_EMAIL, "password": settings.ADMIN_PASSWORD},
    )
    assert resp.status_code == 200

    marker = "SECRET-JD-MARKER-123"
    job_payload = {
        "title": "Privacy Engineer",
        "location": "Remote",
        "public_summary": "We care about privacy",
        "private_jd": f"This JD contains the marker: {marker}",
        "status": "open",
        "skills": [{"skill_name": "Python", "must_have": True}],
    }
    job_id = (await async_client.post("/api/jobs/", json=job_payload)).json()["id"]
    draft_id = (await async_client.post("/api/jobs/", json={**job_payload, "title": "Draft Job", "status": "draft"})).json()["id"]
    closed_id = (await async_client.post("/api/jobs/", json={**job_payload, "title": "Closed Job", "status": "closed"})).json()["id"]

    # Candidate 2 applies first
    async_client.cookies.clear()
    await async_client.post(
        "/api/auth/register",
        json={"email": "cand_priv2@example.com", "password": "CandPass123", "consent": True},
    )
    pdf_bytes = make_pdf("Privacy candidate 2 resume with Python")
    r_app2 = await async_client.post(
        "/api/applications/apply",
        data={"job_id": str(job_id), "consent": "true"},
        files={"file": ("c2.pdf", pdf_bytes, "application/pdf")},
    )
    assert r_app2.status_code == 200
    assert marker not in r_app2.text

    # Candidate 1 registers and checks EVERY candidate-reachable endpoint
    async_client.cookies.clear()
    await async_client.post(
        "/api/auth/register",
        json={"email": "cand_priv1@example.com", "password": "CandPass123", "consent": True},
    )

    # 1. Public job list (marker absent, draft/closed hidden, no must_have)
    resp = await async_client.get("/api/jobs/public")
    assert resp.status_code == 200
    assert marker not in resp.text
    assert "must_have" not in resp.text
    ids = [job["id"] for job in resp.json()]
    assert job_id in ids and draft_id not in ids and closed_id not in ids

    # 2. Public job detail & wrong/draft/closed IDs
    resp = await async_client.get(f"/api/jobs/public/{job_id}")
    assert resp.status_code == 200
    assert marker not in resp.text
    assert (await async_client.get(f"/api/jobs/public/{draft_id}")).status_code == 404
    assert (await async_client.get(f"/api/jobs/public/{closed_id}")).status_code == 404
    assert (await async_client.get("/api/jobs/public/999999")).status_code == 404

    # 3. Cross-candidate isolation: Candidate 1 does NOT see Candidate 2's application
    me_before = await async_client.get("/api/applications/me")
    assert me_before.status_code == 200
    assert me_before.json() == []

    # 4. Candidate 1 applies -> no marker, no score, no flag, no skill results
    r_app1 = await async_client.post(
        "/api/applications/apply",
        data={"job_id": str(job_id), "consent": "true"},
        files={"file": ("c1.pdf", pdf_bytes, "application/pdf")},
    )
    assert r_app1.status_code == 200
    assert marker not in r_app1.text
    for forbidden in ("overall_score", "semantic_score", "skill_coverage", "flags", "skill_breakdown"):
        assert forbidden not in r_app1.json()

    me_after = await async_client.get("/api/applications/me")
    assert me_after.status_code == 200
    assert marker not in me_after.text
    assert len(me_after.json()) == 1
    assert set(me_after.json()[0].keys()) == {"job_title", "status", "last_change"}

    # 5. Candidate self-check with own JD never exposes company private JD marker
    sc = await async_client.post(
        "/api/candidates/self-check",
        data={"jd_text": "Need Python developer", "resume_text": "Python developer experience", "consent": "true"},
    )
    assert sc.status_code == 200
    assert marker not in sc.text

    # 6. Candidate forbidden on admin routes; unauthenticated -> 401
    assert (await async_client.get(f"/api/jobs/{job_id}")).status_code == 403
    assert (await async_client.get(f"/api/admin/jobs/{job_id}/ranked")).status_code == 403
    async_client.cookies.clear()
    assert (await async_client.post("/api/jobs/", json=job_payload)).status_code == 401
    assert (await async_client.get(f"/api/admin/jobs/{job_id}/ranked")).status_code == 401
