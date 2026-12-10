"""
Integration tests that run exclusively against the Qwen backend.

These tests are skipped automatically on machines where:
  - torch / transformers are not installed, OR
  - the Qwen models have not been downloaded yet (HF_HOME cache miss on first run
    can be pre-populated with: python scripts/download_qwen_models.py)

Run manually:
    SCORER_BACKEND=qwen pytest backend/app/tests/test_qwen_scorer.py -v
"""
import importlib.util
import os

import pytest

# ---------------------------------------------------------------------------
# Skip guard — skip the entire module if torch/transformers are absent
# ---------------------------------------------------------------------------
_has_torch = importlib.util.find_spec("torch") is not None
_has_tf = importlib.util.find_spec("transformers") is not None

pytestmark = pytest.mark.skipif(
    not (_has_torch and _has_tf),
    reason="torch and transformers must be installed to run Qwen tests",
)

# Force the backend to qwen for every test in this file regardless of .env
os.environ["SCORER_BACKEND"] = "qwen"
os.environ["MODEL_TIER"] = "light"

from backend.app.services.scoring import (  # noqa: E402  (import after env override)
    _get_qwen_models,
    classify_requirement_label,
    score_candidate,
)


# ---------------------------------------------------------------------------
# Model loading
# ---------------------------------------------------------------------------

def test_qwen_models_load():
    """Qwen3-Embedding-0.6B and Qwen3-Reranker-0.6B must load without error."""
    bundle = _get_qwen_models("light")
    assert bundle["embed_id"] == "Qwen/Qwen3-Embedding-0.6B"
    assert bundle["rerank_id"] == "Qwen/Qwen3-Reranker-0.6B"
    assert bundle["emb_model"] is not None
    assert bundle["rerank_model"] is not None


# ---------------------------------------------------------------------------
# Semantic scoring with real Qwen embeddings + reranker
# ---------------------------------------------------------------------------

def test_qwen_strong_match_scores_high():
    """A resume that directly mirrors the JD should score above 60 semantically."""
    jd = (
        "Design and build scalable REST APIs using FastAPI and SQLAlchemy.\n"
        "Manage and optimise PostgreSQL databases.\n"
        "Write unit and integration tests with pytest."
    )
    resume = (
        "Experience\n"
        "Designed and built scalable REST APIs with FastAPI and SQLAlchemy for a fintech platform.\n"
        "Managed and optimised PostgreSQL databases including query tuning and migrations.\n"
        "Wrote comprehensive unit and integration tests using pytest, achieving 90% coverage.\n"
        "Skills\nPython, FastAPI, SQLAlchemy, PostgreSQL, pytest"
    )
    skills = [
        {"skill_name": "python", "must_have": True},
        {"skill_name": "fastapi", "must_have": True},
        {"skill_name": "postgresql", "must_have": False},
    ]
    res = score_candidate(
        masked_resume=resume,
        jd_text=jd,
        job_skills=skills,
        runtime_cfg={"scorer_backend": "qwen", "model_tier": "light"},
    )
    assert res["model_names"]["backend"] == "qwen"
    assert res["semantic_score"] >= 60.0, f"Expected semantic >= 60, got {res['semantic_score']}"
    assert res["skill_coverage"] == 100.0
    assert res["overall_score"] >= 60.0


def test_qwen_weak_match_scores_lower_than_strong():
    """An unrelated resume should score lower than a matching one."""
    jd = "Build machine learning pipelines with PyTorch and scikit-learn."
    strong_resume = (
        "Experience\n"
        "Built end-to-end ML pipelines using PyTorch and scikit-learn.\n"
        "Trained transformer models and deployed them to production.\n"
        "Skills\nPython, PyTorch, scikit-learn"
    )
    weak_resume = (
        "Experience\n"
        "Managed office supplies and scheduled meetings for the executive team.\n"
        "Processed invoices in Excel.\n"
        "Skills\nMicrosoft Office, Excel"
    )
    skills = [{"skill_name": "pytorch", "must_have": True}]
    strong = score_candidate(
        masked_resume=strong_resume,
        jd_text=jd,
        job_skills=skills,
        runtime_cfg={"scorer_backend": "qwen", "model_tier": "light"},
    )
    weak = score_candidate(
        masked_resume=weak_resume,
        jd_text=jd,
        job_skills=skills,
        runtime_cfg={"scorer_backend": "qwen", "model_tier": "light"},
    )
    assert strong["semantic_score"] > weak["semantic_score"], (
        f"Strong ({strong['semantic_score']}) should beat weak ({weak['semantic_score']})"
    )


def test_qwen_requirement_evidence_structure():
    """Every requirement evidence entry must have the required fields."""
    res = score_candidate(
        masked_resume="Experience\nBuilt Python REST APIs with FastAPI.",
        jd_text="Build REST APIs.\nWrite tests.",
        job_skills=[],
        runtime_cfg={"scorer_backend": "qwen", "model_tier": "light"},
    )
    assert res["model_names"]["backend"] == "qwen"
    assert len(res["requirement_evidence"]) == 2
    for ev in res["requirement_evidence"]:
        assert "requirement" in ev
        assert "score" in ev
        assert "label" in ev
        assert ev["label"] in ("strong", "partial", "gap")
        assert "top_evidence" in ev
        assert len(ev["top_evidence"]) <= 5
        for item in ev["top_evidence"]:
            assert "section" in item
            assert "text" in item
            assert "embedding_similarity" in item
            assert "rerank_probability" in item


def test_qwen_empty_jd_handled():
    res = score_candidate(
        masked_resume="Experience\nPython developer.",
        jd_text="",
        job_skills=[{"skill_name": "python", "must_have": True}],
        runtime_cfg={"scorer_backend": "qwen", "model_tier": "light"},
    )
    assert res["semantic_score"] == 0.0
    assert res["requirement_evidence"] == []


def test_qwen_empty_resume_handled():
    res = score_candidate(
        masked_resume="",
        jd_text="Build scalable FastAPI services.",
        job_skills=[{"skill_name": "python", "must_have": True}],
        runtime_cfg={"scorer_backend": "qwen", "model_tier": "light"},
    )
    assert res["semantic_score"] == 0.0
    assert res["skill_coverage"] == 0.0
    assert res["requirement_evidence"][0]["label"] == "gap"


def test_qwen_requirement_cache_hit():
    """Second identical call with same job_id must return requirement_cache_hit=True."""
    from backend.app.db import SessionLocal
    from backend.app.models import Job, User

    db = SessionLocal()
    try:
        admin = db.query(User).filter(User.role == "admin").first()
        job = Job(
            title="Qwen Cache Test Job",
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
        cfg = {"scorer_backend": "qwen", "model_tier": "light"}

        first = score_candidate("Python FastAPI", job.private_jd, skills, runtime_cfg=cfg, db=db, job_id=job.id)
        second = score_candidate("Python FastAPI", job.private_jd, skills, runtime_cfg=cfg, db=db, job_id=job.id)

        assert first["requirement_cache_hit"] is False
        assert second["requirement_cache_hit"] is True
    finally:
        db.close()


def test_qwen_overall_score_math():
    """overall_score must equal the JD-relevant weighted factor blend."""
    res = score_candidate(
        masked_resume=(
            "Experience\n"
            "Built Python APIs. Managed Docker containers. Wrote pytest tests."
        ),
        jd_text="Build Python APIs.\nDeploy with Docker.\nWrite tests.",
        job_skills=[
            {"skill_name": "python", "must_have": True},
            {"skill_name": "docker", "must_have": False},
        ],
        runtime_cfg={"scorer_backend": "qwen", "model_tier": "light"},
    )
    # Overall is the profile-weighted factor blend (weights come from the
    # default profiles / admin settings — never hardcoded here).
    from backend.app.services.scoring import _blend_overall, _jd_relevant_factors

    expected = _blend_overall(res["factors"], res["profile_weights"], _jd_relevant_factors("Build Python APIs.\nDeploy with Docker.\nWrite tests."))
    assert res["overall_score"] == expected
