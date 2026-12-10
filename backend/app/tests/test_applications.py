import io
import pytest
from docx import Document
from httpx import AsyncClient

from app.core.config import settings


def _make_docx_bytes(text: str) -> bytes:
    doc = Document()
    for line in text.splitlines():
        doc.add_paragraph(line)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


@pytest.mark.asyncio
async def test_apply_valid_pdf_low_text_and_docx(async_client: AsyncClient, make_pdf):
    async_client.cookies.clear()
    resp = await async_client.post(
        "/api/auth/login",
        json={"identifier": settings.ADMIN_EMAIL, "password": settings.ADMIN_PASSWORD},
    )
    assert resp.status_code == 200

    job_id = (
        await async_client.post(
            "/api/jobs/",
            json={
                "title": "PDF Job",
                "location": "Remote",
                "public_summary": "Desc",
                "private_jd": "Build Python APIs.",
                "status": "open",
                "skills": [{"skill_name": "python", "must_have": True}],
            },
        )
    ).json()["id"]

    async_client.cookies.clear()
    await async_client.post(
        "/api/auth/register",
        json={"email": "cand1@example.com", "password": "Pass123!", "consent": True},
    )

    # Valid minimal PDF with very little text -> 200, text_quality == "low"
    pdf_content = make_pdf("Hi")
    resp = await async_client.post(
        "/api/applications/apply",
        data={"job_id": str(job_id), "consent": "true"},
        files={"file": ("test.pdf", pdf_content, "application/pdf")},
    )
    assert resp.status_code == 200
    app_id = resp.json()["application_id"]
    assert "overall_score" not in resp.json()

    resp = await async_client.get("/api/applications/me")
    assert resp.status_code == 200
    apps = resp.json()
    assert len(apps) == 1
    assert set(apps[0].keys()) == {"job_title", "status", "last_change"}
    assert apps[0]["job_title"] == "PDF Job" and apps[0]["status"] == "Received"

    # Admin verifies text_quality == "low" on minimal PDF
    async_client.cookies.clear()
    await async_client.post(
        "/api/auth/login",
        json={"identifier": settings.ADMIN_EMAIL, "password": settings.ADMIN_PASSWORD},
    )
    det = await async_client.get(f"/api/admin/applications/{app_id}")
    assert det.status_code == 200
    assert det.json()["text_quality"] == "low"

    # Candidate re-applies with rich DOCX -> text_quality == "ok"
    async_client.cookies.clear()
    await async_client.post(
        "/api/auth/login",
        json={"email": "cand1@example.com", "password": "Pass123!"},
    )
    docx_bytes = _make_docx_bytes(
        "Experience\nBuilt production Python FastAPI microservices and PostgreSQL pipelines.\nSkills\nPython, FastAPI"
    )
    resp = await async_client.post(
        "/api/applications/apply",
        data={"job_id": str(job_id), "consent": "true"},
        files={
            "file": (
                "resume.docx",
                docx_bytes,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert resp.status_code == 200

    async_client.cookies.clear()
    await async_client.post(
        "/api/auth/login",
        json={"identifier": settings.ADMIN_EMAIL, "password": settings.ADMIN_PASSWORD},
    )
    det2 = await async_client.get(f"/api/admin/applications/{app_id}")
    assert det2.json()["text_quality"] == "ok"


@pytest.mark.asyncio
async def test_apply_rejects_bad_files_size_empty_corrupt_and_consent(async_client: AsyncClient, make_pdf):
    async_client.cookies.clear()
    await async_client.post(
        "/api/auth/login",
        json={"identifier": settings.ADMIN_EMAIL, "password": settings.ADMIN_PASSWORD},
    )
    job_id = (
        await async_client.post(
            "/api/jobs/",
            json={
                "title": "Validation Job",
                "location": "Remote",
                "public_summary": "Desc",
                "private_jd": "Details",
                "status": "open",
                "skills": [],
            },
        )
    ).json()["id"]

    async_client.cookies.clear()
    await async_client.post(
        "/api/auth/register",
        json={"email": "cand2@example.com", "password": "Pass123!", "consent": True},
    )

    # Renamed .exe pretending to be PDF
    resp = await async_client.post(
        "/api/applications/apply",
        data={"job_id": str(job_id), "consent": "true"},
        files={"file": ("malware.pdf", b"MZ\x90\x00...", "application/pdf")},
    )
    assert resp.status_code == 400

    # Empty 0-byte file
    resp = await async_client.post(
        "/api/applications/apply",
        data={"job_id": str(job_id), "consent": "true"},
        files={"file": ("empty.pdf", b"", "application/pdf")},
    )
    assert resp.status_code == 400

    # Oversized (> 5 MB)
    big = b"%PDF-1.4\n" + (b"A" * (5 * 1024 * 1024 + 10))
    resp = await async_client.post(
        "/api/applications/apply",
        data={"job_id": str(job_id), "consent": "true"},
        files={"file": ("huge.pdf", big, "application/pdf")},
    )
    assert resp.status_code == 400

    # Corrupt PDF -> 400
    resp = await async_client.post(
        "/api/applications/apply",
        data={"job_id": str(job_id), "consent": "true"},
        files={"file": ("corrupt.pdf", b"%PDF-1.4\nnot_a_real_pdf", "application/pdf")},
    )
    assert resp.status_code == 400

    # Corrupt DOCX -> 400
    resp = await async_client.post(
        "/api/applications/apply",
        data={"job_id": str(job_id), "consent": "true"},
        files={"file": ("broken.docx", b"PK\x03\x04corrupt_zip", "application/octet-stream")},
    )
    assert resp.status_code == 400

    # Missing consent -> 400
    resp = await async_client.post(
        "/api/applications/apply",
        data={"job_id": str(job_id), "consent": "false"},
        files={"file": ("test.pdf", make_pdf("Hello"), "application/pdf")},
    )
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_reapply_versions_and_all_status_transitions(async_client: AsyncClient, make_pdf):
    async_client.cookies.clear()
    await async_client.post(
        "/api/auth/login",
        json={"identifier": settings.ADMIN_EMAIL, "password": settings.ADMIN_PASSWORD},
    )
    job_id = (
        await async_client.post(
            "/api/jobs/",
            json={
                "title": "Reapply Job",
                "location": "Remote",
                "public_summary": "Desc",
                "private_jd": "Details",
                "status": "open",
                "skills": [],
            },
        )
    ).json()["id"]

    async_client.cookies.clear()
    await async_client.post(
        "/api/auth/register",
        json={"email": "cand3@example.com", "password": "Pass123!", "consent": True},
    )

    data = {"job_id": str(job_id), "consent": "true"}
    assert (
        await async_client.post(
            "/api/applications/apply",
            data=data,
            files={"file": ("first.pdf", make_pdf("First version resume"), "application/pdf")},
        )
    ).status_code == 200
    r2 = await async_client.post(
        "/api/applications/apply",
        data=data,
        files={"file": ("second.pdf", make_pdf("Second version resume"), "application/pdf")},
    )
    assert r2.status_code == 200
    app_id = r2.json()["application_id"]

    # Candidate sees 1 application and is forbidden from versions & status PATCH
    assert len((await async_client.get("/api/applications/me")).json()) == 1
    assert (await async_client.get(f"/api/applications/versions/{app_id}")).status_code == 403
    assert (await async_client.patch(f"/api/applications/status/{app_id}", data={"new_status": "Shortlisted"})).status_code == 403

    # Admin checks versions and transitions through Under review -> Shortlisted -> Not selected
    async_client.cookies.clear()
    await async_client.post(
        "/api/auth/login",
        json={"identifier": settings.ADMIN_EMAIL, "password": settings.ADMIN_PASSWORD},
    )
    versions = await async_client.get(f"/api/applications/versions/{app_id}")
    assert versions.status_code == 200
    assert len(versions.json()) == 2

    for st in ("Under review", "Shortlisted", "Not selected"):
        r_st = await async_client.patch(f"/api/applications/status/{app_id}", data={"new_status": st})
        assert r_st.status_code == 200
        assert r_st.json()["status"] == st

    detail = await async_client.get(f"/api/admin/applications/{app_id}")
    hist_statuses = [h["new_status"] for h in detail.json()["status_history"]]
    assert "Under review" in hist_statuses and "Shortlisted" in hist_statuses and "Not selected" in hist_statuses

    # Candidate sees updated status in /me
    async_client.cookies.clear()
    await async_client.post(
        "/api/auth/login",
        json={"email": "cand3@example.com", "password": "Pass123!"},
    )
    me = await async_client.get("/api/applications/me")
    assert me.json()[0]["status"] == "Not selected"


@pytest.mark.asyncio
async def test_candidate_cannot_apply_to_draft_or_closed_job(async_client: AsyncClient, make_pdf):
    async_client.cookies.clear()
    await async_client.post(
        "/api/auth/login",
        json={"identifier": settings.ADMIN_EMAIL, "password": settings.ADMIN_PASSWORD},
    )
    draft_id = (
        await async_client.post(
            "/api/jobs/",
            json={
                "title": "Draft Job",
                "location": "Remote",
                "public_summary": "Desc",
                "private_jd": "Details",
                "status": "draft",
                "skills": [],
            },
        )
    ).json()["id"]
    closed_id = (
        await async_client.post(
            "/api/jobs/",
            json={
                "title": "Closed Job",
                "location": "Remote",
                "public_summary": "Desc",
                "private_jd": "Details",
                "status": "closed",
                "skills": [],
            },
        )
    ).json()["id"]

    async_client.cookies.clear()
    await async_client.post(
        "/api/auth/register",
        json={"email": "cand4@example.com", "password": "Pass123!", "consent": True},
    )
    pdf_bytes = make_pdf("Resume")
    r_draft = await async_client.post(
        "/api/applications/apply",
        data={"job_id": str(draft_id), "consent": "true"},
        files={"file": ("test.pdf", pdf_bytes, "application/pdf")},
    )
    assert r_draft.status_code == 404

    r_closed = await async_client.post(
        "/api/applications/apply",
        data={"job_id": str(closed_id), "consent": "true"},
        files={"file": ("test.pdf", pdf_bytes, "application/pdf")},
    )
    assert r_closed.status_code == 404
