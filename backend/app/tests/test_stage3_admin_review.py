import io
import uuid
import pytest
from docx import Document
from httpx import AsyncClient

from app.core.config import settings
from backend.app.db import SessionLocal
from backend.app.models import AnalysisResult, Application


def _make_docx(text: str) -> bytes:
    doc = Document()
    for line in text.splitlines():
        doc.add_paragraph(line)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


async def _login_admin(client: AsyncClient):
    client.cookies.clear()
    resp = await client.post(
        "/api/auth/login",
        json={"identifier": settings.ADMIN_EMAIL, "password": settings.ADMIN_PASSWORD},
    )
    assert resp.status_code == 200


async def _register_and_apply(client: AsyncClient, job_id: int, email: str, resume_text: str) -> int:
    client.cookies.clear()
    await client.post("/api/auth/register", json={"email": email, "password": "CandPass123!", "consent": True})
    resp = await client.post(
        "/api/applications/apply",
        data={"job_id": str(job_id), "consent": "true"},
        files={
            "file": (
                f"{email}.docx",
                _make_docx(resume_text),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert resp.status_code == 200
    return resp.json()["application_id"]


@pytest.mark.asyncio
async def test_stage3_admin_review_workflow(async_client: AsyncClient, monkeypatch):
    await _login_admin(async_client)
    j1 = (
        await async_client.post(
            "/api/jobs/",
            json={
                "title": "Stage 3 Backend",
                "location": "Remote",
                "public_summary": "Backend role",
                "private_jd": "Build Python FastAPI services.\nManage PostgreSQL databases.",
                "status": "open",
                "skills": [
                    {"skill_name": "python", "must_have": True},
                    {"skill_name": "fastapi", "must_have": True},
                    {"skill_name": "docker", "must_have": False},
                ],
            },
        )
    ).json()["id"]

    j2 = (
        await async_client.post(
            "/api/jobs/",
            json={
                "title": "Other Job",
                "location": "Remote",
                "public_summary": "Other role",
                "private_jd": "React UI development.",
                "status": "open",
                "skills": [{"skill_name": "react", "must_have": True}],
            },
        )
    ).json()["id"]

    tag = uuid.uuid4().hex[:6]
    a1 = await _register_and_apply(
        async_client,
        j1,
        f"strong_{tag}@example.com",
        "Experience\nBuilt Python FastAPI services.\nManaged PostgreSQL databases.\nSkills\nPython, FastAPI, Docker, Kubernetes",
    )
    a2 = await _register_and_apply(
        async_client,
        j1,
        f"=cmd_{tag}@example.com",
        "Experience\nBuilt Python scripts.\nSkills\nPython",
    )
    a3 = await _register_and_apply(
        async_client,
        j1,
        f"unfinished_{tag}@example.com",
        "Experience\nMarketing and sales coordination.",
    )
    other_app = await _register_and_apply(
        async_client,
        j2,
        f"other_{tag}@example.com",
        "Experience\nReact developer.",
    )

    await _login_admin(async_client)

    # Reject empty application_ids and wrong-job IDs on analyze
    assert (await async_client.post(f"/api/admin/jobs/{j1}/analyze", json={"application_ids": []})).status_code == 400
    assert (await async_client.post(f"/api/admin/jobs/{j1}/analyze", json={"application_ids": [a1, other_app]})).status_code == 400

    # Mark a3 failed with error text to verify failed detail returns state + error + no scores & unfinished sorts last
    db = SessionLocal()
    try:
        rec3 = db.query(AnalysisResult).filter(AnalysisResult.application_id == a3).first()
        rec3.analysis_state = "failed"
        rec3.error = "Model load failed"
        db.commit()
    finally:
        db.close()

    fail_detail = await async_client.get(f"/api/admin/applications/{a3}")
    assert fail_detail.status_code == 200
    fd = fail_detail.json()
    assert fd["analysis_state"] == "failed"
    assert fd["error"] == "Model load failed"
    assert fd["overall_score"] is None and fd["semantic_score"] is None
    assert (await async_client.get("/api/admin/applications/999999")).status_code == 404

    # Analyze all with duplicate skipped count when one is pending
    db = SessionLocal()
    try:
        rec2 = db.query(AnalysisResult).filter(AnalysisResult.application_id == a2).first()
        rec2.analysis_state = "pending"
        db.commit()
    finally:
        db.close()

    batch_resp = await async_client.post(f"/api/admin/jobs/{j1}/analyze", json={})
    assert batch_resp.status_code == 200
    assert batch_resp.json()["skipped_duplicates"] >= 1
    assert batch_resp.json()["queued"] >= 1

    # Verify one failure in run_batch_analysis does not stop remaining items
    from backend.app.services import analysis as analysis_mod

    orig_run = analysis_mod.run_application_analysis

    def flaky_run(app_id, *args, **kwargs):
        if app_id == a3:
            raise RuntimeError("boom on a3")
        return orig_run(app_id, *args, **kwargs)

    # Test directly with run_application_analysis catching inside real loop
    db = SessionLocal()
    try:
        orig_score = analysis_mod.score_candidate

        def selective_boom(masked_resume, jd_text, job_skills, **kwargs):
            if "Marketing" in masked_resume:
                raise RuntimeError("One item failed")
            return orig_score(masked_resume, jd_text, job_skills, **kwargs)

        monkeypatch.setattr(analysis_mod, "score_candidate", selective_boom)
        analysis_mod.queue_application_analysis(db, a2, force=True)
        analysis_mod.queue_application_analysis(db, a3, force=True)
        analysis_mod.run_batch_analysis([a3, a2])
        db.expire_all()
        assert db.query(AnalysisResult).filter_by(application_id=a3).first().analysis_state == "failed"
        assert db.query(AnalysisResult).filter_by(application_id=a2).first().analysis_state == "done"
        monkeypatch.undo()
    finally:
        db.close()

    # Ranked table: default desc + rank + missing_must_have_only filter + unfinished last
    resp = await async_client.get(f"/api/admin/jobs/{j1}/ranked")
    assert resp.status_code == 200
    items = resp.json()["items"]
    assert [it["application_id"] for it in items] == [a1, a2, a3]
    assert items[0]["rank"] == 1 and items[1]["rank"] == 2 and items[2]["rank"] is None
    assert "Human recruiter makes the final hiring decision" in resp.json()["decision_policy"]

    mh_only = await async_client.get(f"/api/admin/jobs/{j1}/ranked?missing_must_have_only=true")
    assert mh_only.status_code == 200
    assert [it["application_id"] for it in mh_only.json()["items"]] == [a2]

    # Asc sort still puts unfinished (a3) last; invalid sort returns 422
    items_asc = (await async_client.get(f"/api/admin/jobs/{j1}/ranked?sort_by=overall_score&sort_dir=asc")).json()["items"]
    assert items_asc[-1]["application_id"] == a3
    assert (await async_client.get(f"/api/admin/jobs/{j1}/ranked?sort_by=private_jd")).status_code == 422

    # Candidate detail: extra_skills, original resume_text + masked_text, safe resume download
    detail = await async_client.get(f"/api/admin/applications/{a1}")
    assert detail.status_code == 200
    d = detail.json()
    assert "kubernetes" in d["skill_breakdown"]["extra_skills"]
    assert d["resume_text"] and d["masked_text"]

    dl = await async_client.get(f"/api/admin/applications/{a1}/resume")
    assert dl.status_code == 200 and dl.content.startswith(b"PK\x03\x04")

    # Path traversal protection on resume download
    db = SessionLocal()
    orig_path = None
    try:
        app_row = db.query(Application).filter(Application.id == a2).first()
        orig_path = app_row.resume_path
        app_row.resume_path = "C:/Windows/System32/drivers/etc/hosts"
        db.commit()
        assert (await async_client.get(f"/api/admin/applications/{a2}/resume")).status_code == 403
    finally:
        app_row = db.query(Application).filter(Application.id == a2).first()
        app_row.resume_path = orig_path
        db.commit()
        db.close()

    # Compare 2 candidates returns requirement_rows (one row per requirement)
    cmp_ok = await async_client.post(f"/api/admin/jobs/{j1}/compare", json={"application_ids": [a1, a2]})
    assert cmp_ok.status_code == 200
    assert len(cmp_ok.json()["candidates"]) == 2
    assert len(cmp_ok.json()["requirement_rows"]) >= 1

    assert (await async_client.post(f"/api/admin/jobs/{j1}/compare", json={"application_ids": [a1]})).status_code == 422
    assert (await async_client.post(f"/api/admin/jobs/{j1}/compare", json={"application_ids": [a1, a2, a3, other_app]})).status_code == 422
    assert (await async_client.post(f"/api/admin/jobs/{j1}/compare", json={"application_ids": [a1, a1]})).status_code == 422
    assert (await async_client.post(f"/api/admin/jobs/{j1}/compare", json={"application_ids": [a1, other_app]})).status_code == 400
    assert (await async_client.post(f"/api/admin/jobs/{j1}/compare", json={"application_ids": [a1, 999999]})).status_code == 404

    # CSV export exact headers + BOM + formula injection protection
    csv_resp = await async_client.get(f"/api/admin/jobs/{j1}/export.csv")
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.headers["content-type"]
    assert csv_resp.content.startswith(b"\xef\xbb\xbf")
    csv_text = csv_resp.content.decode("utf-8-sig")
    first_line = csv_text.splitlines()[0]
    assert first_line == "rank,email,overall,semantic,skill_coverage,must_have_coverage,flags,status,applied_date"
    assert f"'=cmd_{tag}@example.com" in csv_text
