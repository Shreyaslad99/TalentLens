
"""
Integration tests for the TalentLens Qwen scoring backend.

Compatible with contextual skill matching, hybrid retrieval,
related-skill inference and JD-aware scoring.

Run:
    py -3.11 -m pytest backend/app/tests/test_qwen_scorer.py -v
"""

import importlib.util

import pytest


# ============================================================
# DEPENDENCY CHECK
# ============================================================

_has_torch = importlib.util.find_spec("torch") is not None
_has_tf = importlib.util.find_spec("transformers") is not None

pytestmark = pytest.mark.skipif(
    not (_has_torch and _has_tf),
    reason="torch and transformers are required for Qwen tests",
)


from backend.app.services.scoring import (
    _get_qwen_models,
    _blend_overall,
    _jd_relevant_factors,
    score_candidate,
)


# ============================================================
# SHARED QWEN CONFIGURATION
# ============================================================

QWEN_CONFIG = {
    "scorer_backend": "qwen",
    "model_tier": "light",
}


def _score(resume, jd, skills, **kwargs):
    """Run scoring explicitly using the Qwen backend."""

    return score_candidate(
        masked_resume=resume,
        jd_text=jd,
        job_skills=skills,
        runtime_cfg=dict(QWEN_CONFIG),
        **kwargs,
    )


def _skill_evidence(result):
    """Convert skill evidence into a searchable dictionary."""

    return {
        item.get(
            "required_skill",
            item.get("skill", ""),
        ).lower(): item
        for item in result["skill_breakdown"]["skill_evidence"]
    }


# ============================================================
# 1. MODEL LOADING
# ============================================================

def test_qwen_models_load():

    bundle = _get_qwen_models("light")

    assert bundle["embed_id"] == (
        "Qwen/Qwen3-Embedding-0.6B"
    )

    assert bundle["rerank_id"] == (
        "Qwen/Qwen3-Reranker-0.6B"
    )

    assert bundle["emb_model"] is not None

    assert bundle["rerank_model"] is not None


# ============================================================
# 2. STRONG MATCH WITH CONTEXTUAL SKILL SCORING
# ============================================================

def test_qwen_strong_match_scores_high():

    jd = (
        "Design and build scalable REST APIs using "
        "FastAPI and SQLAlchemy.\n"
        "Manage and optimise PostgreSQL databases.\n"
        "Write unit and integration tests with pytest."
    )

    resume = (
        "Experience\n"
        "Designed and built scalable REST APIs with "
        "FastAPI and SQLAlchemy for a fintech platform.\n"
        "Managed and optimised PostgreSQL databases "
        "including query tuning and migrations.\n"
        "Wrote comprehensive unit and integration tests "
        "using pytest, achieving 90% coverage.\n"
        "Skills\n"
        "Python, FastAPI, SQLAlchemy, PostgreSQL, pytest"
    )

    skills = [
        {
            "skill_name": "python",
            "must_have": True,
        },
        {
            "skill_name": "fastapi",
            "must_have": True,
        },
        {
            "skill_name": "postgresql",
            "must_have": False,
        },
    ]

    res = _score(resume, jd, skills)

    assert res["model_names"]["backend"] == "qwen"

    # Strong semantic relevance.
    assert res["semantic_score"] >= 60.0, (
        f"Expected semantic >= 60, "
        f"got {res['semantic_score']}"
    )

    # Contextual scoring does not require every detected
    # skill to receive full practical-evidence credit.
    assert 85.0 <= res["skill_coverage"] <= 100.0

    assert res["overall_score"] >= 60.0

    # Mandatory skills must still be satisfied.
    assert res["must_have_ratio"] == "2/2"

    assert res["must_have_coverage"] == pytest.approx(
        100.0
    )

    breakdown = res["skill_breakdown"]

    assert breakdown["has_missing_must_have"] is False

    evidence = _skill_evidence(res)

    assert "python" in evidence
    assert "fastapi" in evidence
    assert "postgresql" in evidence

    python_evidence = evidence["python"]
    fastapi_evidence = evidence["fastapi"]
    postgres_evidence = evidence["postgresql"]

    # Python is supported by related practical evidence
    # through FastAPI rather than an explicit Python
    # implementation statement.
    assert python_evidence["score_percent"] == (
        pytest.approx(80.0)
    )

    assert python_evidence["match_type"] == "related"

    assert python_evidence["related_skill"] == "fastapi"

    assert python_evidence["context_type"] == (
        "practical_evidence"
    )

    assert python_evidence["status"] == "matched"

    # Direct practical evidence should receive full credit.
    assert fastapi_evidence["score_percent"] == (
        pytest.approx(100.0)
    )

    assert postgres_evidence["score_percent"] == (
        pytest.approx(100.0)
    )

    assert fastapi_evidence["status"] == "matched"

    assert postgres_evidence["status"] == "matched"

    assert (
        fastapi_evidence["score_percent"]
        > python_evidence["score_percent"]
    )

    # Validate the complete requirement analysis.
    assert len(res["requirement_evidence"]) == 3

    for requirement in res["requirement_evidence"]:

        assert 0.0 <= requirement["score"] <= 1.0

        assert requirement["label"] in (
            "strong",
            "partial",
            "gap",
        )


# ============================================================
# 3. STRONG MATCH VS WEAK MATCH
# ============================================================

def test_qwen_weak_match_scores_lower_than_strong():

    jd = (
        "Build machine learning pipelines "
        "with PyTorch and scikit-learn."
    )

    strong_resume = (
        "Experience\n"
        "Built end-to-end ML pipelines using "
        "PyTorch and scikit-learn.\n"
        "Trained transformer models and deployed "
        "them to production.\n"
        "Skills\n"
        "Python, PyTorch, scikit-learn"
    )

    weak_resume = (
        "Experience\n"
        "Managed office supplies and scheduled "
        "meetings for the executive team.\n"
        "Processed invoices in Excel.\n"
        "Skills\n"
        "Microsoft Office, Excel"
    )

    skills = [
        {
            "skill_name": "pytorch",
            "must_have": True,
        }
    ]

    strong = _score(
        strong_resume,
        jd,
        skills,
    )

    weak = _score(
        weak_resume,
        jd,
        skills,
    )

    assert strong["model_names"]["backend"] == "qwen"

    assert weak["model_names"]["backend"] == "qwen"

    assert strong["semantic_score"] > weak["semantic_score"]

    assert strong["skill_coverage"] > weak["skill_coverage"]

    assert strong["overall_score"] > weak["overall_score"]

    assert strong["must_have_ratio"] == "1/1"

    assert weak["must_have_ratio"] == "0/1"

    assert weak["skill_breakdown"][
        "has_missing_must_have"
    ] is True


# ============================================================
# 4. REQUIREMENT EVIDENCE STRUCTURE
# ============================================================

def test_qwen_requirement_evidence_structure():

    res = _score(
        resume=(
            "Experience\n"
            "Built Python REST APIs with FastAPI."
        ),
        jd="Build REST APIs.\nWrite tests.",
        skills=[],
    )

    assert res["model_names"]["backend"] == "qwen"

    assert len(res["requirement_evidence"]) == 2

    for ev in res["requirement_evidence"]:

        assert "requirement" in ev

        assert "score" in ev

        assert "label" in ev

        assert "components" in ev

        assert "top_evidence" in ev

        assert 0.0 <= ev["score"] <= 1.0

        assert ev["label"] in (
            "strong",
            "partial",
            "gap",
        )

        assert set(ev["components"]) == {
            "reranker",
            "embedding",
            "skills",
        }

        for value in ev["components"].values():

            assert 0.0 <= value <= 1.0

        assert len(ev["top_evidence"]) <= 5

        for item in ev["top_evidence"]:

            assert "section" in item

            assert "text" in item

            assert "embedding_similarity" in item

            assert "rerank_probability" in item

            assert item["text"].strip()

            assert (
                -1.0
                <= item["embedding_similarity"]
                <= 1.0
            )

            assert (
                0.0
                <= item["rerank_probability"]
                <= 1.0
            )


# ============================================================
# 5. EMPTY JD HANDLING
# ============================================================

def test_qwen_empty_jd_handled():

    res = _score(
        resume="Experience\nPython developer.",
        jd="",
        skills=[
            {
                "skill_name": "python",
                "must_have": True,
            }
        ],
    )

    assert res["semantic_score"] == 0.0

    assert res["overall_score"] == 0.0

    assert res["requirement_evidence"] == []


# ============================================================
# 6. EMPTY RESUME HANDLING
# ============================================================

def test_qwen_empty_resume_handled():

    res = _score(
        resume="",
        jd="Build scalable FastAPI services.",
        skills=[
            {
                "skill_name": "python",
                "must_have": True,
            }
        ],
    )

    assert res["semantic_score"] == 0.0

    assert res["skill_coverage"] == 0.0

    assert res["overall_score"] == 0.0

    assert res["must_have_ratio"] == "0/1"

    assert res["requirement_evidence"]

    assert res["requirement_evidence"][0]["label"] == "gap"

    assert not res["requirement_evidence"][0]["top_evidence"]


# ============================================================
# 7. REQUIREMENT CACHE AND INVALIDATION
# ============================================================

def test_qwen_requirement_cache_hit():

    from backend.app.db import SessionLocal
    from backend.app.models import Job, User

    db = SessionLocal()

    try:

        admin = (
            db.query(User)
            .filter(User.role == "admin")
            .first()
        )

        assert admin is not None

        job = Job(
            title="Qwen Cache Test Job",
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

        # First call creates the requirement cache.
        first = _score(
            "Python FastAPI",
            job.private_jd,
            skills,
            db=db,
            job_id=job.id,
        )

        # Second identical call reuses the cache.
        second = _score(
            "Python FastAPI",
            job.private_jd,
            skills,
            db=db,
            job_id=job.id,
        )

        assert first["requirement_cache_hit"] is False

        assert second["requirement_cache_hit"] is True

        assert first["overall_score"] == pytest.approx(
            second["overall_score"],
            abs=0.05,
        )

        # Changed JD must invalidate the old cache.
        third = _score(
            "Python FastAPI",
            "Build distributed Rust systems.",
            skills,
            db=db,
            job_id=job.id,
        )

        assert third["requirement_cache_hit"] is False

    finally:

        db.close()


# ============================================================
# 8. OVERALL SCORE MATHEMATICS
# ============================================================

def test_qwen_overall_score_math():

    jd = (
        "Build Python APIs.\n"
        "Deploy with Docker.\n"
        "Write tests."
    )

    res = _score(
        resume=(
            "Experience\n"
            "Built Python APIs. "
            "Managed Docker containers. "
            "Wrote pytest tests."
        ),
        jd=jd,
        skills=[
            {
                "skill_name": "python",
                "must_have": True,
            },
            {
                "skill_name": "docker",
                "must_have": False,
            },
        ],
    )

    relevant = _jd_relevant_factors(jd)

    expected = _blend_overall(
        res["factors"],
        res["profile_weights"],
        relevant,
    )

    assert res["overall_score"] == pytest.approx(
        expected,
        abs=0.02,
    )

    assert set(res["factors"]) == {
        "technical_skills",
        "semantic_relevance",
        "practical_experience",
        "projects",
        "education",
        "certifications",
    }

    for factor_score in res["factors"].values():

        assert 0.0 <= factor_score <= 100.0

    effective_weights = res.get(
        "effective_profile_weights",
        {},
    )

    if effective_weights:

        assert sum(
            effective_weights.values()
        ) == pytest.approx(
            100.0,
            abs=0.05,
        )

        for factor, weight in effective_weights.items():

            assert weight >= 0.0

            if factor not in relevant:

                assert weight == pytest.approx(0.0)


# ============================================================
# 9. IRRELEVANT EVIDENCE FILTERING
# ============================================================

def test_qwen_irrelevant_resume_evidence_is_filtered():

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

    res = _score(
        resume,
        jd,
        skills,
    )

    assert res["model_names"]["backend"] == "qwen"

    assert res["must_have_ratio"] == "0/1"

    assert res["skill_coverage"] == 0.0

    for requirement in res["requirement_evidence"]:

        assert requirement["label"] == "gap"

        assert requirement["components"]["skills"] == 0.0

        assert not requirement["top_evidence"], (
            "Unrelated resume sentences were returned "
            f"as evidence: {requirement['top_evidence']}"
        )


# ============================================================
# 10. PRACTICAL EVIDENCE VS SKILLS-LIST MENTION
# ============================================================

def test_qwen_practical_evidence_scores_above_skills_list():

    jd = (
        "Develop Python applications using FastAPI."
    )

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

    practical = _score(
        practical_resume,
        jd,
        skills,
    )

    listed = _score(
        skills_only_resume,
        jd,
        skills,
    )

    assert practical["skill_coverage"] > (
        listed["skill_coverage"]
    )

    assert practical["factors"]["practical_experience"] > (
        listed["factors"]["practical_experience"]
    )

    assert practical["overall_score"] > (
        listed["overall_score"]
    )

    practical_evidence = _skill_evidence(practical)

    listed_evidence = _skill_evidence(listed)

    assert practical_evidence["python"][
        "score_percent"
    ] == pytest.approx(100.0)

    assert listed_evidence["python"][
        "score_percent"
    ] == pytest.approx(15.0)


# ============================================================
# 11. BALANCED PARTIAL REQUIREMENT MATCHING
# ============================================================

def test_qwen_partial_and_requirement_receives_credit():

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

    partial = _score(
        resume=(
            "Experience\n"
            "Deployed applications using Docker."
        ),
        jd=jd,
        skills=skills,
    )

    full = _score(
        resume=(
            "Experience\n"
            "Deployed applications using Docker "
            "and Kubernetes."
        ),
        jd=jd,
        skills=skills,
    )

    partial_component = partial[
        "requirement_evidence"
    ][0]["components"]["skills"]

    full_component = full[
        "requirement_evidence"
    ][0]["components"]["skills"]

    assert 0.0 < partial_component < 1.0

    assert full_component > partial_component

    # Balanced AND formula:
    # 70% average + 30% minimum.
    assert partial_component == pytest.approx(
        0.425,
        abs=0.01,
    )

    assert full_component == pytest.approx(
        1.0,
        abs=0.01,
    )

    assert partial["must_have_ratio"] == "1/2"

    assert full["must_have_ratio"] == "2/2"

    assert partial["skill_breakdown"][
        "has_missing_must_have"
    ] is True

    assert full["skill_breakdown"][
        "has_missing_must_have"
    ] is False

    assert full["overall_score"] > partial["overall_score"]


# ============================================================
# 12. ALTERNATIVE SKILL REQUIREMENTS
# ============================================================

def test_qwen_alternative_cloud_skills():

    jd = "Experience with AWS or Azure."

    skills = [
        {
            "skill_name": "AWS or Azure",
            "must_have": True,
        }
    ]

    res = _score(
        resume=(
            "Experience\n"
            "Deployed production services using AWS."
        ),
        jd=jd,
        skills=skills,
    )

    assert res["model_names"]["backend"] == "qwen"

    # AWS alone satisfies the OR requirement.
    assert res["must_have_ratio"] == "1/1"

    assert res["must_have_coverage"] == pytest.approx(
        100.0
    )

    assert res["skill_breakdown"][
        "has_missing_must_have"
    ] is False

    assert res["requirement_evidence"][0][
        "components"
    ]["skills"] == pytest.approx(
        1.0,
        abs=0.01,
    )
