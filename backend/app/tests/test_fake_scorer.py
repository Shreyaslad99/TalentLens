from datetime import timedelta

from backend.app.core.config import settings
from backend.app.db import SessionLocal
from backend.app.models import Application, Job, JobSkill, User, utcnow
from backend.app.services.analysis import (
    queue_application_analysis,
    reset_stuck_analyses,
    run_application_analysis,
)
from backend.app.services.scoring import classify_requirement_label, score_candidate


def test_top5_then_rerank_and_weights():
    jd = (
        "Build scalable REST APIs with FastAPI and SQLAlchemy.\n"
        "Manage PostgreSQL databases and migrations."
    )
    resume = (
        "Summary\nBackend engineer with 4 years experience.\n"
        "Experience\n"
        "Built scalable REST APIs with FastAPI and SQLAlchemy in production.\n"
        "Managed PostgreSQL databases and Alembic migrations.\n"
        "Wrote unit tests with pytest.\n"
        "Deployed Docker containers on Linux.\n"
        "Configured CI/CD workflows.\n"
        "Mentored junior engineers.\n"
        "Skills\nPython, FastAPI, Postgres"
    )
    skills = [
        {"skill_name": "python", "must_have": True},
        {"skill_name": "fastapi", "must_have": True},
        {"skill_name": "postgres", "must_have": False},
    ]
    res = score_candidate(masked_resume=resume, jd_text=jd, job_skills=skills)
    # Accept any configured backend — we just validate structure and math
    assert res["model_names"]["backend"] in ("fake", "sbert", "qwen")
    assert res["skill_coverage"] == 100.0
    assert res["must_have_ratio"] == "2/2"
    # Overall is the profile-weighted blend of the six factors, with
    # JD-irrelevant factors' weight redistributed (see _blend_overall).
    from backend.app.services.scoring import _blend_overall, _jd_relevant_factors

    assert res["candidate_profile"] in ("internship", "fresher", "experienced")
    assert set(res["factors"]) == {
        "technical_skills", "semantic_relevance", "practical_experience",
        "projects", "education", "certifications",
    }
    expected_overall = _blend_overall(res["factors"], res["profile_weights"], _jd_relevant_factors(jd))
    assert res["overall_score"] == expected_overall
    assert len(res["requirement_evidence"]) == 2
    for ev in res["requirement_evidence"]:
        assert len(ev["top_evidence"]) <= 5
        assert set(ev["components"]) == {"reranker", "embedding", "skills"}


def test_threshold_labels_strong_partial_gap():
    assert classify_requirement_label(0.80, 0.72, 0.45) == "strong"
    assert classify_requirement_label(0.60, 0.72, 0.45) == "partial"
    assert classify_requirement_label(0.20, 0.72, 0.45) == "gap"


def test_must_have_ratio_three_of_four():
    skills = [
        {"skill_name": "python", "must_have": True},
        {"skill_name": "fastapi", "must_have": True},
        {"skill_name": "postgres", "must_have": True},
        {"skill_name": "docker", "must_have": True},
    ]
    res = score_candidate(
        masked_resume="Experience\nBuilt Python FastAPI APIs with Postgres.",
        jd_text="Build Python FastAPI APIs.",
        job_skills=skills,
    )
    assert res["must_have_ratio"] == "3/4"
    assert res["must_have_coverage"] == 75.0


def test_empty_jd_handled():
    res = score_candidate(
        masked_resume="Experience\nPython developer.",
        jd_text="",
        job_skills=[{"skill_name": "python", "must_have": True}],
    )
    assert res["semantic_score"] == 0.0
    assert res["requirement_evidence"] == []


def test_empty_resume_handled():
    res = score_candidate(
        masked_resume="",
        jd_text="Build scalable FastAPI services.",
        job_skills=[{"skill_name": "python", "must_have": True}],
    )
    assert res["semantic_score"] == 0.0
    assert res["skill_coverage"] == 0.0
    assert res["requirement_evidence"][0]["label"] == "gap"


def test_requirement_embedding_cache_and_invalidation():
    db = SessionLocal()
    try:
        admin = db.query(User).filter(User.role == "admin").first()
        job = Job(
            title="Cache Job",
            location="Remote",
            public_summary="Summary",
            private_jd="Build FastAPI REST services.\nManage PostgreSQL databases.",
            status="open",
            owner_id=admin.id,
        )
        db.add(job)
        db.commit()
        db.refresh(job)

        skills = [{"skill_name": "python", "must_have": True}]
        first = score_candidate("Python FastAPI", job.private_jd, skills, db=db, job_id=job.id)
        second = score_candidate("Python FastAPI", job.private_jd, skills, db=db, job_id=job.id)
        assert first["requirement_cache_hit"] is False
        assert second["requirement_cache_hit"] is True

        # Change JD -> cache invalidated & recomputed
        third = score_candidate("Python FastAPI", "Completely new Rust systems JD.", skills, db=db, job_id=job.id)
        assert third["requirement_cache_hit"] is False
    finally:
        db.close()


def test_no_duplicate_queue_stuck_pending_reset_and_forced_error(monkeypatch):
    db = SessionLocal()
    try:
        admin = db.query(User).filter(User.role == "admin").first()
        cand = User(email="stuck_cand@example.com", password_hash="x", role="candidate", consent=True)
        db.add(cand)
        db.flush()

        job = Job(
            title="Stuck Test Job",
            location="Remote",
            public_summary="Summary",
            private_jd="Build Python APIs.",
            status="open",
            owner_id=admin.id,
        )
        db.add(job)
        db.flush()
        db.add(JobSkill(job_id=job.id, skill_name="python", must_have=True))

        app_obj = Application(
            job_id=job.id,
            candidate_id=cand.id,
            status="Received",
            resume_text="Built Python APIs",
            masked_text="Built Python APIs",
            text_quality="low",
            consent=True,
        )
        db.add(app_obj)
        db.commit()
        db.refresh(app_obj)

        rec1, q1 = queue_application_analysis(db, app_obj.id)
        assert q1 is True
        assert rec1.analysis_state == "pending"

        # Second queue while active pending -> no duplicate queue
        rec2, q2 = queue_application_analysis(db, app_obj.id)
        assert q2 is False
        assert rec2.id == rec1.id

        # Simulate stuck pending older than STUCK_PENDING_MINUTES (10m)
        rec1.queued_at = utcnow() - timedelta(minutes=settings.STUCK_PENDING_MINUTES + 2)
        db.commit()
        assert reset_stuck_analyses(db) >= 1
        db.refresh(rec1)
        assert rec1.analysis_state == "failed"

        # Forced scorer error marks analysis_state == "failed" without crashing
        import backend.app.services.analysis as analysis_mod

        def boom(*args, **kwargs):
            raise RuntimeError("Simulated scorer failure")

        monkeypatch.setattr(analysis_mod, "score_candidate", boom)
        queue_application_analysis(db, app_obj.id, force=True)
        run_application_analysis(app_obj.id, db=db)
        db.refresh(rec1)
        assert rec1.analysis_state == "failed"
        assert "Simulated scorer failure" in (rec1.error or "")

        # Restore and complete cleanly; flags never auto-reject
        monkeypatch.undo()
        queue_application_analysis(db, app_obj.id, force=True)
        run_application_analysis(app_obj.id, db=db)
        db.refresh(rec1)
        db.refresh(app_obj)
        assert rec1.analysis_state == "done"
        assert app_obj.status == "Received"
    finally:
        db.close()


def test_jd_relevant_missing_evidence_keeps_weight():
    from backend.app.services.scoring import _blend_overall, _jd_relevant_factors

    factors = {"technical_skills": 100, "semantic_relevance": 100,
               "practical_experience": 100, "projects": 0,
               "education": 100, "certifications": 100}
    weights = {"technical_skills": 40, "semantic_relevance": 25,
               "practical_experience": 20, "projects": 10,
               "education": 3, "certifications": 2}
    relevant = _jd_relevant_factors("Build Python APIs.")
    assert _blend_overall(factors, weights, relevant) == 89.47
