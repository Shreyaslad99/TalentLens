import pytest
from httpx import AsyncClient

ADMIN_ROUTES = [
    ("POST", "/api/jobs/suggest-skills", {"jd_text": "Python"}),
    ("POST", "/api/jobs/", {"title": "T", "location": "L", "public_summary": "S", "private_jd": "P", "status": "draft", "skills": []}),
    ("GET", "/api/jobs/", None),
    ("GET", "/api/jobs/1", None),
    ("PUT", "/api/jobs/1", {"title": "U"}),
    ("PATCH", "/api/applications/status/1", {"new_status": "Shortlisted"}),
    ("GET", "/api/applications/versions/1", None),
    ("GET", "/api/admin/jobs/1/ranked", None),
    ("GET", "/api/admin/jobs/1/export.csv", None),
    ("GET", "/api/admin/applications/1", None),
    ("GET", "/api/admin/applications/1/resume", None),
    ("POST", "/api/admin/jobs/1/analyze", {}),
    ("POST", "/api/admin/jobs/1/compare", {"application_ids": [1, 2]}),
    ("DELETE", "/api/admin/applications/1", None),
    ("POST", "/api/admin/retention/purge", None),
    ("GET", "/api/admin/audit-logs", None),
    ("GET", "/api/admin/settings", None),
    ("PUT", "/api/admin/settings", {"retention_days": 180}),
]


@pytest.mark.asyncio
async def test_every_admin_route_rejects_unauthenticated_401_and_candidate_403(async_client: AsyncClient):
    # 1. Unauthenticated -> 401 on every admin route
    async_client.cookies.clear()
    for method, path, payload in ADMIN_ROUTES:
        if method == "PATCH":
            resp = await async_client.request(method, path, data=payload)
        elif payload is not None:
            resp = await async_client.request(method, path, json=payload)
        else:
            resp = await async_client.request(method, path)
        assert resp.status_code == 401, f"Expected 401 for {method} {path}, got {resp.status_code}"

    # 2. Candidate -> 403 on every admin route
    reg = await async_client.post(
        "/api/auth/register",
        json={"email": "perm_cand@example.com", "password": "CandPass123!", "consent": True},
    )
    assert reg.status_code == 200

    for method, path, payload in ADMIN_ROUTES:
        if method == "PATCH":
            resp = await async_client.request(method, path, data=payload)
        elif payload is not None:
            resp = await async_client.request(method, path, json=payload)
        else:
            resp = await async_client.request(method, path)
        assert resp.status_code == 403, f"Expected 403 for {method} {path}, got {resp.status_code}"
