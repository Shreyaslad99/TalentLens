import uuid
import pytest
from httpx import AsyncClient

from app.core.config import settings


async def admin_login(async_client: AsyncClient):
    async_client.cookies.clear()
    resp = await async_client.post(
        "/api/auth/login",
        json={"identifier": settings.ADMIN_EMAIL, "password": settings.ADMIN_PASSWORD},
    )
    assert resp.status_code == 200
    assert "access_token" not in resp.json()


async def candidate_register_and_login(async_client: AsyncClient):
    async_client.cookies.clear()
    unique_email = f"cand_{uuid.uuid4().hex[:8]}@example.com"
    payload = {"email": unique_email, "password": "CandPass123", "role": "candidate", "consent": True}
    resp = await async_client.post("/api/auth/register", json=payload)
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_job_status_flow_and_skills(async_client: AsyncClient):
    await admin_login(async_client)

    draft_job = {
        "title": "Draft Engineer",
        "location": "Remote",
        "public_summary": "Draft job",
        "private_jd": "Secret JD",
        "status": "draft",
        "skills": [
            {"skill_name": "  Python ", "must_have": True},
            {"skill_name": "Docker", "must_have": False},
        ],
    }
    resp = await async_client.post("/api/jobs/", json=draft_job)
    assert resp.status_code == 200
    job_id = resp.json()["id"]
    assert [s["skill_name"] for s in resp.json()["skills"]] == ["python", "docker"]
    assert resp.json()["skills"][0]["must_have"] is True

    # Invalid transition draft -> closed
    resp = await async_client.put(f"/api/jobs/{job_id}", json={"status": "closed"})
    assert resp.status_code == 400

    # Valid transition draft -> open
    resp = await async_client.put(f"/api/jobs/{job_id}", json={"status": "open"})
    assert resp.status_code == 200
    assert resp.json()["status"] == "open"

    # Candidate sees open job in public list & detail with skill names only (never must_have)
    await candidate_register_and_login(async_client)
    resp = await async_client.get("/api/jobs/public")
    assert resp.status_code == 200
    pub = next(j for j in resp.json() if j["id"] == job_id)
    assert pub["skills"] == ["python", "docker"]
    assert "must_have" not in str(pub)

    resp = await async_client.get(f"/api/jobs/public/{job_id}")
    assert resp.status_code == 200
    assert "private_jd" not in resp.json()
    assert resp.json()["skills"] == ["python", "docker"]

    # Admin closes job (open -> closed)
    await admin_login(async_client)
    resp = await async_client.put(f"/api/jobs/{job_id}", json={"status": "closed"})
    assert resp.status_code == 200
    assert resp.json()["status"] == "closed"

    # Candidate gets 404 for closed job
    await candidate_register_and_login(async_client)
    resp = await async_client.get(f"/api/jobs/public/{job_id}")
    assert resp.status_code == 404

    # Admin fetches full job and reopens (closed -> open)
    await admin_login(async_client)
    resp = await async_client.get(f"/api/jobs/{job_id}")
    assert resp.status_code == 200
    assert resp.json()["private_jd"] == "Secret JD"

    resp = await async_client.put(f"/api/jobs/{job_id}", json={"title": "Updated Title", "status": "open"})
    assert resp.status_code == 200
    assert resp.json()["title"] == "Updated Title"

    # Candidate cannot edit job -> 403
    await candidate_register_and_login(async_client)
    resp = await async_client.put(f"/api/jobs/{job_id}", json={"title": "Bad Edit"})
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_job_skill_validation_rejects_empty_duplicates_and_over_50(async_client: AsyncClient):
    await admin_login(async_client)
    base = {
        "title": "Val Job",
        "location": "Remote",
        "public_summary": "Summary",
        "private_jd": "JD",
        "status": "draft",
    }

    # Empty skill name -> 422
    r_empty = await async_client.post("/api/jobs/", json={**base, "skills": [{"skill_name": "   ", "must_have": True}]})
    assert r_empty.status_code == 422

    # Duplicate skill name (case-insensitive) -> 422
    r_dup = await async_client.post(
        "/api/jobs/",
        json={**base, "skills": [{"skill_name": "Python", "must_have": True}, {"skill_name": "python", "must_have": False}]},
    )
    assert r_dup.status_code == 422

    # > 50 skills -> 422
    many = [{"skill_name": f"skill_{i}", "must_have": False} for i in range(51)]
    r_many = await async_client.post("/api/jobs/", json={**base, "skills": many})
    assert r_many.status_code == 422
