
from datetime import timedelta

import pytest

from backend.app.core.config import settings
from backend.app.db import SessionLocal
from backend.app.models import (
    Application,
    Job,
    JobSkill,
    User,
    utcnow,
)
from backend.app.services.analysis import (
    queue_application_analysis,
    reset_stuck_analyses,
    run_application_analysis,
)
from backend.app.services.scoring import (
    classify_requirement_label,
    score_candidate,
    _blend_overall,
    _jd_relevant_factors,
)


# ============================================================
# 1. SCORING STRUCTURE AND CONTEXTUAL SKILL COVERAGE
# ============================================================

def test_top5_then_rerank_and_weights():

    jd = (
        "Build scalable REST APIs with FastAPI and SQLAlchemy.\n"
        "Manage PostgreSQL databases and migrations."
    )

    resume = (
        "Summary\n"
        "Backend engineer with 4 years experience.\n"
        "Experience\n"
        "Built scalable REST APIs with FastAPI and SQLAlchemy "
        "in production.\n"
        "Managed PostgreSQL databases and Alembic migrations.\n"
        "Wrote unit tests with pytest.\n"
        "Deployed Docker containers on Linux.\n"
        "Configured CI/CD workflows.\n"
        "Mentored junior engineers.\n"
        "Skills\n"
        "Python, FastAPI, Postgres"
    )

    skills = [
        {"skill_name": "python", "must_have": True},
        {"skill_name": "fastapi", "must_have": True},
        {"skill_name": "postgres", "must_have": False},
    ]

    res = score_candidate(
        masked_resume=resume,
        jd_text=jd,
        job_skills=skills,
    )

    # Validate configured backend.
    assert res["model_names"]["backend"] in (
        "fake",
        "sbert",
        "qwen",
    )

    # Contextual matching gives lower credit to skills
    # listed without practical evidence.
    assert 80.0 <= res["skill_coverage"] < 100.0

    assert res["must_have_ratio"] == "2/2"
    assert res["must_have_coverage"] == 100.0

    breakdown = res["skill_breakdown"]

    evidence = {
        item.get(
            "required_skill",
            item.get("skill", ""),
        ).lower(): item
        for item in breakdown.get("skill_evidence", [])
    }

    assert "python" in evidence
    assert "fastapi" in evidence
  
    python_evidence = evidence["python"]
    assert python_evidence["score_percent"] == pytest.approx(
    80.0
    )

    assert python_evidence["match_type"] == "related"

    assert python_evidence["related_skill"] == "fastapi"

    assert python_evidence["context_type"] == "practical_evidence"

    assert python_evidence["status"] == "matched"

# Related evidence must not receive full direct-skill credit.
    assert python_evidence["score_percent"] < 100.0

    # FastAPI has explicit practical evidence.
    assert evidence["fastapi"]["score_percent"] == pytest.approx(
        100.0
    )

    assert (
        evidence["fastapi"]["score_percent"]
        > evidence["python"]["score_percent"]
    )

    assert evidence["python"]["status"] == "matched"
    assert evidence["fastapi"]["status"] == "matched"

    # Automatically extracted JD skills must not change
    # the number of explicitly mandatory skills.
    assert res["must_have_ratio"] == "2/2"

    # Validate candidate profile.
    assert res["candidate_profile"] in (
        "internship",
        "fresher",
        "experienced",
    )

    # Validate scoring factors.
    assert set(res["factors"]) == {
        "technical_skills",
        "semantic_relevance",
        "practical_experience",
        "projects",
        "education",
        "certifications",
    }

    for score in res["factors"].values():
        assert 0.0 <= score <= 100.0

    relevant = _jd_relevant_factors(jd)

    expected_overall = _blend_overall(
        res["factors"],
        res["profile_weights"],
        relevant,
    )

    assert res["overall_score"] == pytest.approx(
        expected_overall,
        abs=0.02,
    )

    # Validate effective weight redistribution.
    effective_weights = res.get(
        "effective_profile_weights", {}
    )

    if effective_weights:
        assert sum(
            effective_weights.values()
        ) == pytest.approx(100.0, abs=0.05)

        for factor, weight in effective_weights.items():
            assert weight >= 0.0

            if factor not in relevant:
                assert weight == pytest.approx(0.0)

    # Validate requirement evidence.
    assert len(res["requirement_evidence"]) == 2

    for ev in res["requirement_evidence"]:

        assert len(ev["top_evidence"]) <= 5

        assert set(ev["components"]) == {
            "reranker",
            "embedding",
            "skills",
        }

        assert ev["label"] in (
            "strong",
            "partial",
            "gap",
        )

        assert 0.0 <= ev["score"] <= 1.0

        for value in ev["components"].values():
            assert 0.0 <= value <= 1.0


# ============================================================
# 2. REQUIREMENT CLASSIFICATION
# ============================================================

def test_threshold_labels_strong_partial_gap():

    assert classify_requirement_label(
        0.80, 0.72, 0.45
    ) == "strong"

    assert classify_requirement_label(
        0.60, 0.72, 0.45
    ) == "partial"

    assert classify_requirement_label(
        0.20, 0.72, 0.45
    ) == "gap"


# ============================================================
# 3. MANDATORY SKILL COVERAGE
# ============================================================

def test_must_have_ratio_three_of_four():

    skills = [
        {"skill_name": "python", "must_have": True},
        {"skill_name": "fastapi", "must_have": True},
        {"skill_name": "postgres", "must_have": True},
        {"skill_name": "docker", "must_have": True},
    ]

    res = score_candidate(
        masked_resume=(
            "Experience\n"
            "Built Python FastAPI APIs with Postgres."
        ),
        jd_text="Build Python FastAPI APIs.",
        job_skills=skills,
    )

    assert res["must_have_ratio"] == "3/4"

    assert res["must_have_coverage"] == pytest.approx(
        75.0
    )

    breakdown = res["skill_breakdown"]

    missing = [
        str(skill).lower()
        for skill in breakdown.get(
            "missing_must_have", []
        )
    ]

    assert "docker" in missing

    assert breakdown.get(
        "has_missing_must_have"
    ) is True


# ============================================================
# 4. EMPTY JD HANDLING
# ============================================================

def test_empty_jd_handled():

    res = score_candidate(
        masked_resume=(
            "Experience\nPython developer."
        ),
        jd_text="",
        job_skills=[
            {
                "skill_name": "python",
                "must_have": True,
            }
        ],
    )

    assert res["semantic_score"] == 0.0

    assert res["requirement_evidence"] == []

    assert res["overall_score"] == 0.0


# ============================================================
# 5. EMPTY RESUME HANDLING
# ============================================================

def test_empty_resume_handled():

    res = score_candidate(
        masked_resume="",
        jd_text="Build scalable FastAPI services.",
        job_skills=[
            {
                "skill_name": "python",
                "must_have": True,
            }
        ],
    )

    assert res["semantic_score"] == 0.0

    assert res["skill_coverage"] == 0.0

    assert res["overall_score"] == 0.0

    assert res["requirement_evidence"]

    assert res["requirement_evidence"][0]["label"] == "gap"


# ============================================================
# 6. REQUIREMENT EMBEDDING CACHE
# ============================================================

def test_requirement_embedding_cache_and_invalidation():

    db = SessionLocal()

    try:

        admin = (
            db.query(User)
            .filter(User.role == "admin")
            .first()
        )

        job = Job(
            title="Cache Job",
            location="Remote",
            public_summary="Summary",
            private_jd=(
                "Build FastAPI REST services.\n"
                "Manage PostgreSQL databases."
            ),
            status="open",
            owner_id=admin.id,
        )

        db.add(job)
        db.commit()
        db.refresh(job)

        skills = [
            {
                "skill_name": "python",
                "must_have": True,
            }
        ]

        first = score_candidate(
            "Python FastAPI",
            job.private_jd,
            skills,
            db=db,
            job_id=job.id,
        )

        second = score_candidate(
            "Python FastAPI",
            job.private_jd,
            skills,
            db=db,
            job_id=job.id,
        )

        assert first["requirement_cache_hit"] is False

        assert second["requirement_cache_hit"] is True

        # Changing the JD must invalidate the cache.
        third = score_candidate(
            "Python FastAPI",
            "Completely new Rust systems JD.",
            skills,
            db=db,
            job_id=job.id,
        )

        assert third["requirement_cache_hit"] is False

    finally:
        db.close()


# ============================================================
# 7. ANALYSIS QUEUE, RECOVERY AND SECURE ERROR HANDLING
# ============================================================

def test_no_duplicate_queue_stuck_pending_reset_and_forced_error(
    monkeypatch,
):

    db = SessionLocal()

    try:

        admin = (
            db.query(User)
            .filter(User.role == "admin")
            .first()
        )

        cand = User(
            email="stuck_cand@example.com",
            password_hash="x",
            role="candidate",
            consent=True,
        )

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

        db.add(
            JobSkill(
                job_id=job.id,
                skill_name="python",
                must_have=True,
            )
        )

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

        # First queue request.
        rec1, q1 = queue_application_analysis(
            db,
            app_obj.id,
        )

        assert q1 is True

        assert rec1.analysis_state == "pending"

        # Duplicate queue request must be rejected.
        rec2, q2 = queue_application_analysis(
            db,
            app_obj.id,
        )

        assert q2 is False

        assert rec2.id == rec1.id

        # Simulate a stuck pending analysis.
        rec1.queued_at = utcnow() - timedelta(
            minutes=settings.STUCK_PENDING_MINUTES + 2
        )

        db.commit()

        assert reset_stuck_analyses(db) >= 1

        db.refresh(rec1)

        assert rec1.analysis_state == "failed"

        # Simulate a scorer failure.
        import backend.app.services.analysis as analysis_mod

        def boom(*args, **kwargs):
            raise RuntimeError(
                "Simulated scorer failure"
            )

        # Scoped monkeypatch restores the original scorer
        # without undoing unrelated fixture patches.
        with monkeypatch.context() as patch:

            patch.setattr(
                analysis_mod,
                "score_candidate",
                boom,
            )

            queue_application_analysis(
                db,
                app_obj.id,
                force=True,
            )

            run_application_analysis(
                app_obj.id,
                db=db,
            )

            db.refresh(rec1)

            assert rec1.analysis_state == "failed"

            # Validate sanitized error handling.
            assert rec1.error == (
                "Analysis failed: RuntimeError"
            )

            # Internal exception messages must not leak.
            assert "Simulated scorer failure" not in (
                rec1.error or ""
            )

        # Original scorer is restored.
        queue_application_analysis(
            db,
            app_obj.id,
            force=True,
        )

        run_application_analysis(
            app_obj.id,
            db=db,
        )

        db.refresh(rec1)
        db.refresh(app_obj)

        assert rec1.analysis_state == "done"

        # Automated scoring must never auto-reject.
        assert app_obj.status == "Received"

    finally:
        db.close()


# ============================================================
# SHARED FACTOR TEST DATA
# ============================================================

def _sample_factors_and_weights():

    factors = {
        "technical_skills": 100,
        "semantic_relevance": 100,
        "practical_experience": 100,
        "projects": 0,
        "education": 100,
        "certifications": 100,
    }

    weights = {
        "technical_skills": 40,
        "semantic_relevance": 25,
        "practical_experience": 20,
        "projects": 10,
        "education": 3,
        "certifications": 2,
    }

    return factors, weights


# ============================================================
# 8. JD-RELEVANT MISSING EVIDENCE MUST KEEP ITS WEIGHT
# ============================================================

def test_jd_relevant_missing_evidence_keeps_weight():

    factors, weights = _sample_factors_and_weights()

    jd = (
        "Experienced Python developer required.\n"
        "Build Python APIs.\n"
        "Must demonstrate relevant technical projects."
    )

    relevant = _jd_relevant_factors(jd)

    assert "technical_skills" in relevant

    assert "semantic_relevance" in relevant

    assert "practical_experience" in relevant

    assert "projects" in relevant

    assert "education" not in relevant

    assert "certifications" not in relevant

    score = _blend_overall(
        factors,
        weights,
        relevant,
    )

    # Active weight = 40 + 25 + 20 + 10 = 95
    # Earned weighted score = 85
    expected = (85.0 / 95.0) * 100.0

    assert score == pytest.approx(
        expected,
        abs=0.01,
    )

    assert score < 100.0


# ============================================================
# 9. JD-IRRELEVANT FACTORS MUST BE EXCLUDED
# ============================================================

def test_jd_irrelevant_factors_redistribute_weight():

    factors, weights = _sample_factors_and_weights()

    jd = "Build Python APIs."

    relevant = _jd_relevant_factors(jd)

    assert "technical_skills" in relevant

    assert "semantic_relevance" in relevant

    assert "projects" not in relevant

    assert "education" not in relevant

    assert "certifications" not in relevant

    score = _blend_overall(
        factors,
        weights,
        relevant,
    )

    # Projects are not required by this JD.
    # Missing project evidence must not reduce the score.
    assert score == pytest.approx(
        100.0,
        abs=0.01,
    )


# ============================================================
# 10. BALANCED PARTIAL SKILL MATCHING
# ============================================================

def test_partial_and_requirement_receives_credit():

    jd = (
        "Deploy applications using Docker and Kubernetes."
    )

    skills = [
        {
            "skill_name": "docker",
            "must_have": True,
        },
        {
            "skill_name": "kubernetes",
            "must_have": True,
        },
    ]

    partial = score_candidate(
        masked_resume=(
            "Experience\n"
            "Deployed applications using Docker."
        ),
        jd_text=jd,
        job_skills=skills,
        runtime_cfg={
            "scorer_backend": "fake",
        },
    )

    full = score_candidate(
        masked_resume=(
            "Experience\n"
            "Deployed applications using Docker "
            "and Kubernetes."
        ),
        jd_text=jd,
        job_skills=skills,
        runtime_cfg={
            "scorer_backend": "fake",
        },
    )

    partial_component = partial[
        "requirement_evidence"
    ][0]["components"]["skills"]

    full_component = full[
        "requirement_evidence"
    ][0]["components"]["skills"]

    # One matched skill must receive partial credit.
    assert 0.0 < partial_component < 1.0

    # Full coverage must score higher.
    assert full_component > partial_component

    # Docker = 1.0, Kubernetes = 0.0.
    # 70% average + 30% minimum = 0.35.
    assert partial_component == pytest.approx(
        0.425,
        abs=0.01,
    )

    assert full_component == pytest.approx(
        1.0,
        abs=0.01,
    )

    # Missing mandatory skills must still be reported.
    assert partial["must_have_ratio"] == "1/2"

    assert full["must_have_ratio"] == "2/2"

    assert partial["skill_breakdown"][
        "has_missing_must_have"
    ] is True

    assert full["skill_breakdown"][
        "has_missing_must_have"
    ] is False


# ============================================================
# 11. IRRELEVANT EVIDENCE FILTERING
# ============================================================

def test_irrelevant_resume_evidence_is_filtered():

    jd = (
        "Develop scalable backend APIs using FastAPI."
    )

    resume = (
        "Experience\n"
        "Managed office supplies and scheduled meetings.\n"
        "Processed invoices using Excel.\n"
        "Skills\n"
        "Microsoft Office, Excel, Tally."
    )

    skills = [
        {
            "skill_name": "fastapi",
            "must_have": True,
        }
    ]

    res = score_candidate(
        masked_resume=resume,
        jd_text=jd,
        job_skills=skills,
        runtime_cfg={
            "scorer_backend": "fake",
        },
    )

    assert res["must_have_ratio"] == "0/1"

    assert res["skill_coverage"] == 0.0

    for requirement in res["requirement_evidence"]:

        assert requirement["label"] == "gap"

        assert requirement["components"]["skills"] == 0.0

        assert not requirement.get(
            "top_evidence", []
        )


# ============================================================
# 12. PRACTICAL EVIDENCE VS SKILLS LIST
# ============================================================

def test_practical_evidence_scores_above_skills_list():

    jd = "Develop Python applications using FastAPI."

    skills = [
        {
            "skill_name": "python",
            "must_have": True,
        },
        {
            "skill_name": "fastapi",
            "must_have": True,
        },
    ]

    practical_resume = (
        "Experience\n"
        "Developed Python applications using FastAPI "
        "for production services."
    )

    skills_only_resume = (
        "Skills\n"
        "Python, FastAPI"
    )

    practical = score_candidate(
        masked_resume=practical_resume,
        jd_text=jd,
        job_skills=skills,
        runtime_cfg={
            "scorer_backend": "fake",
        },
    )

    listed = score_candidate(
        masked_resume=skills_only_resume,
        jd_text=jd,
        job_skills=skills,
        runtime_cfg={
            "scorer_backend": "fake",
        },
    )

    assert practical["skill_coverage"] > listed[
        "skill_coverage"
    ]

    assert practical["factors"][
        "practical_experience"
    ] > listed["factors"][
        "practical_experience"
    ]

    assert practical["overall_score"] > listed[
        "overall_score"
    ]


# ============================================================
# 13. OR REQUIREMENT HANDLING
# ============================================================

def test_alternative_cloud_skills():

    jd = "Experience with AWS or Azure."

    skills = [
        {
            "skill_name": "AWS or Azure",
            "must_have": True,
        }
    ]

    res = score_candidate(
        masked_resume=(
            "Experience\n"
            "Deployed production services using AWS."
        ),
        jd_text=jd,
        job_skills=skills,
        runtime_cfg={
            "scorer_backend": "fake",
        },
    )

    # AWS alone satisfies the alternative requirement.
    assert res["must_have_ratio"] == "1/1"

    assert res["must_have_coverage"] == 100.0

    assert res["skill_breakdown"][
        "has_missing_must_have"
    ] is False
