import pytest
from httpx import AsyncClient

from app.core.config import settings


@pytest.mark.asyncio
async def test_health_endpoint(async_client: AsyncClient):
    resp = await async_client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


@pytest.mark.asyncio
async def test_favicon_and_unauthenticated_session(async_client: AsyncClient):
    fav = await async_client.get("/favicon.ico")
    assert fav.status_code == 200
    assert "image/svg+xml" in fav.headers["content-type"]

    session = await async_client.get("/api/auth/session")
    assert session.status_code == 200
    assert session.json() == {"authenticated": False, "user": None}

    async_client.cookies.set("access_token", "invalid.jwt.token")
    bad_session = await async_client.get("/api/auth/session")
    assert bad_session.status_code == 200
    assert bad_session.json() == {"authenticated": False, "user": None}
    async_client.cookies.delete("access_token")


@pytest.mark.asyncio
async def test_register_and_login_cookie_only(async_client: AsyncClient):
    # Admin logs in; token must be in HttpOnly cookie ONLY, never in JSON body
    login_payload = {"identifier": settings.ADMIN_EMAIL, "password": settings.ADMIN_PASSWORD}
    resp = await async_client.post("/api/auth/login", json=login_payload)
    assert resp.status_code == 200
    assert "access_token" not in resp.json()
    assert resp.cookies.get("access_token")
    assert resp.json()["role"] == "admin"

    # Admin creates a job with validated skills
    job_payload = {
        "title": "Software Engineer",
        "location": "Remote",
        "public_summary": "Exciting role",
        "private_jd": "Full responsibilities and salary",
        "status": "open",
        "skills": [{"skill_name": "Python", "must_have": True}],
    }
    resp = await async_client.post("/api/jobs/", json=job_payload)
    assert resp.status_code == 200

    # Public registration ALWAYS creates a candidate even if role="admin" is sent
    cand_payload = {
        "email": "cand@example.com",
        "password": "CandPass123",
        "role": "admin",
        "consent": True,
    }
    resp = await async_client.post("/api/auth/register", json=cand_payload)
    assert resp.status_code == 200
    assert "access_token" not in resp.json()
    assert resp.json()["role"] == "candidate"

    # Login candidate
    resp = await async_client.post(
        "/api/auth/login",
        json={"email": cand_payload["email"], "password": cand_payload["password"]},
    )
    assert resp.status_code == 200
    assert "access_token" not in resp.json()
    assert resp.cookies.get("access_token")

    # Candidate fetches public jobs (private_jd must NOT be present)
    resp = await async_client.get("/api/jobs/public")
    assert resp.status_code == 200
    public_jobs = resp.json()
    assert len(public_jobs) >= 1
    pj = next(j for j in public_jobs if j["title"] == "Software Engineer")
    assert "private_jd" not in pj
    assert "owner_id" not in pj

    # Authenticated session returns user info
    session = await async_client.get("/api/auth/session")
    assert session.status_code == 200
    assert session.json()["authenticated"] is True
    assert session.json()["user"]["email"] == cand_payload["email"]
    assert session.json()["user"]["role"] == "candidate"

    # Candidate tries admin endpoints -> 403
    resp = await async_client.get(f"/api/jobs/{pj['id']}")
    assert resp.status_code == 403
    resp = await async_client.post("/api/jobs/", json=job_payload)
    assert resp.status_code == 403

    # Logout clears cookie
    resp = await async_client.post("/api/auth/logout")
    assert resp.status_code == 200
    resp = await async_client.get("/api/auth/me")
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_auth_me_authenticated_and_unauthenticated(async_client: AsyncClient):
    unauth = await async_client.get("/api/auth/me")
    assert unauth.status_code == 401

    login_resp = await async_client.post(
        "/api/auth/login",
        json={"identifier": settings.ADMIN_EMAIL, "password": settings.ADMIN_PASSWORD},
    )
    assert login_resp.status_code == 200

    me_resp = await async_client.get("/api/auth/me")
    assert me_resp.status_code == 200
    data = me_resp.json()
    assert isinstance(data["id"], int)
    assert data["email"] == settings.ADMIN_EMAIL
    assert data["role"] == "admin"

    await async_client.post("/api/auth/logout")


@pytest.mark.asyncio
async def test_spa_serving_and_api_404(async_client: AsyncClient):
    root_resp = await async_client.get("/")
    assert root_resp.status_code == 200
    assert "text/html" in root_resp.headers["content-type"]

    deep_resp = await async_client.get("/admin/settings")
    assert deep_resp.status_code == 200
    assert "text/html" in deep_resp.headers["content-type"]

    api_missing = await async_client.get("/api/this-route-does-not-exist")
    assert api_missing.status_code == 404
    assert "application/json" in api_missing.headers["content-type"]
    assert api_missing.json() == {"detail": "Not Found"}
