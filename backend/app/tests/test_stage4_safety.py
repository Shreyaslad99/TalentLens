import io
from datetime import timedelta
import pytest
from docx import Document
from docx.shared import Pt, RGBColor
from httpx import ASGITransport, AsyncClient

from app.main import app
from backend.app.core.config import settings
from backend.app.db import SessionLocal
from backend.app.models import Application, Job, User, utcnow
from backend.app.services.antigaming import detect_anti_gaming_flags
from backend.app.services import ner as ner_service


def _make_docx_with_hidden_text() -> bytes:
    doc = Document()
    doc.add_paragraph("Normal resume line with Python experience.")
    p = doc.add_paragraph()
    run = p.add_run("python fastapi docker kubernetes aws postgres")
    run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    run.font.size = Pt(1)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def test_anti_gaming_detectors():
    jd = (
        "Build scalable REST APIs using FastAPI and SQLAlchemy.\n"
        "Design relational schemas in PostgreSQL with Alembic migrations.\n"
        "Deploy containerized microservices with Docker and CI/CD pipelines."
    )
    # 1. Very low text
    low_flags = detect_anti_gaming_flags("tiny", jd)
    assert any(f["code"] == "very_low_text_extraction" for f in low_flags)

    # 2. Hidden/white text
    white_flags = detect_anti_gaming_flags("Normal resume line", jd, hidden_text_findings=["1 white run"])
    assert any(f["code"] == "hidden_or_white_text" for f in white_flags)

    # 3. Skill stuffing (skills only in Skills list with zero experience evidence)
    list_only = (
        "Experience\nManaged retail store operations and customer support.\n"
        "Skills\nPython, FastAPI, Docker, Kubernetes, Postgres, AWS"
    )
    list_flags = detect_anti_gaming_flags(list_only, jd)
    assert any(f["code"] == "skill_stuffing" for f in list_flags)

    # 4. JD pasted verbatim
    pasted = "Summary\n" + jd + "\nSkills: Python"
    jd_flags = detect_anti_gaming_flags(pasted, jd)
    assert any(f["code"] == "jd_pasted_into_resume" for f in jd_flags)


def test_ner_extraction_with_mocked_pipeline(monkeypatch):
    def fake_ner(text):
        return [
            {"entity_group": "ORG", "word": "Acme Corp"},
            {"entity_group": "LOC", "word": "Bengaluru"},
            {"entity_group": "ORG", "word": "Acme Corp"},
        ]

    monkeypatch.setattr(ner_service, "_get_ner_pipeline", lambda: fake_ner)
    out = ner_service.extract_entities("Worked at Acme Corp in Bengaluru", enabled=True)
    assert out["employers"] == ["Acme Corp"]
    assert out["locations"] == ["Bengaluru"]


@pytest.mark.asyncio
async def test_self_check_upload_paste_rate_limit_and_delete_my_data(async_client: AsyncClient):
    async_client.cookies.clear()
    resp = await async_client.post(
        "/api/auth/register",
        json={"email": "selfcheck_user@example.com", "password": "CandPass123!", "consent": True},
    )
    assert resp.status_code == 200

    # Pasted resume text works and returns improvement_tips (no raw admin flags)
    r_paste = await async_client.post(
        "/api/candidates/self-check",
        data={
            "jd_text": "Need Python FastAPI and PostgreSQL engineer",
            "resume_text": "Experience\nBuilt Python scripts.",
            "consent": "true",
        },
    )
    assert r_paste.status_code == 200
    assert "improvement_tips" in r_paste.json() and len(r_paste.json()["improvement_tips"]) >= 1
    assert "flags" not in r_paste.json()

    # Remaining file-based checks all succeed — the hourly rate limit was
    # deliberately removed (candidates may run unlimited self-checks), so the
    # endpoint must keep returning 200 and report remaining_checks_this_hour=None.
    docx_bytes = _make_docx_with_hidden_text()
    for _ in range(settings.SELF_CHECK_LIMIT_PER_HOUR - 1):
        r = await async_client.post(
            "/api/candidates/self-check",
            data={"jd_text": "Need Python FastAPI engineer", "consent": "true"},
            files={"file": ("cv.docx", docx_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        )
        assert r.status_code == 200

    r_over = await async_client.post(
        "/api/candidates/self-check",
        data={"jd_text": "Need Python FastAPI engineer", "consent": "true"},
        files={"file": ("cv.docx", docx_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
    )
    assert r_over.status_code == 200
    assert r_over.json()["remaining_checks_this_hour"] is None

    # Candidate delete-my-data wipes user + logs out
    del_resp = await async_client.delete("/api/candidates/me/data")
    assert del_resp.status_code == 200
    assert (await async_client.get("/api/auth/me")).status_code == 401


@pytest.mark.asyncio
async def test_csrf_protection_and_login_rate_limit():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as raw_client:
        login = await raw_client.post(
            "/api/auth/login",
            json={"identifier": settings.ADMIN_EMAIL, "password": settings.ADMIN_PASSWORD},
        )
        assert login.status_code == 200

        no_csrf = await raw_client.post(
            "/api/jobs/suggest-skills",
            json={"jd_text": "Python and FastAPI required"},
        )
        assert no_csrf.status_code == 403

        csrf = raw_client.cookies.get("csrf_token")
        with_csrf = await raw_client.post(
            "/api/jobs/suggest-skills",
            json={"jd_text": "Python and FastAPI required"},
            headers={"X-CSRF-Token": csrf},
        )
        assert with_csrf.status_code == 200
        names = [s["skill_name"] for s in with_csrf.json()["suggestions"]]
        assert "python" in names and "fastapi" in names

        for _ in range(settings.LOGIN_RATE_LIMIT_PER_MIN):
            await raw_client.post(
                "/api/auth/login",
                json={"identifier": "nobody@example.com", "password": "wrong"},
            )
        rate_resp = await raw_client.post(
            "/api/auth/login",
            json={"identifier": "nobody@example.com", "password": "wrong"},
        )
        assert rate_resp.status_code == 429


@pytest.mark.asyncio
async def test_admin_settings_retention_and_audit_logs(async_client: AsyncClient):
    async_client.cookies.clear()
    await async_client.post(
        "/api/auth/login",
        json={"identifier": settings.ADMIN_EMAIL, "password": settings.ADMIN_PASSWORD},
    )

    upd = await async_client.put(
        "/api/admin/settings",
        json={"model_tier": "balanced", "retention_days": 90, "strong_threshold": 0.75},
    )
    assert upd.status_code == 200
    assert upd.json()["model_tier"] == "balanced"
    assert upd.json()["retention_days"] == 90

    await async_client.put("/api/admin/settings", json={"model_tier": "light", "retention_days": 180})

    db = SessionLocal()
    try:
        job = db.query(Job).first()
        u = User(email="expired_cand@example.com", password_hash="x", role="candidate", consent=True)
        db.add(u)
        db.flush()
        old_app = Application(
            job_id=job.id,
            candidate_id=u.id,
            status="Received",
            created_at=utcnow() - timedelta(days=200),
            consent=True,
        )
        db.add(old_app)
        db.commit()
        old_id = old_app.id
    finally:
        db.close()

    purge = await async_client.post("/api/admin/retention/purge")
    assert purge.status_code == 200
    assert old_id in purge.json()["purged_ids"]

    logs = await async_client.get("/api/admin/audit-logs")
    assert logs.status_code == 200
    assert any(row["action"] == "retention_purge" for row in logs.json())
