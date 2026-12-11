import json
import os
import time
import logging

from datetime import timedelta
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.db import SessionLocal

from backend.app.models import (
    AnalysisResult,
    Application,
    ApplicationVersion,
    Job,
    JobSkill,
    User,
    utcnow,
)

from backend.app.services.antigaming import (
    detect_anti_gaming_flags,
)

from backend.app.services.audit import log_audit

from backend.app.services.masking import (
    mask_personal_data,
)

from backend.app.services.ner import extract_entities

from backend.app.services.scoring import score_candidate

from backend.app.services.settings_service import (
    get_runtime_settings,
)

from backend.app.services.skills import (
    get_active_lexicon,
    load_skill_relationships,
)


# ============================================================
# CONFIGURATION
# ============================================================

logger = logging.getLogger(__name__)

ANALYSIS_VERSION = "3.0"

UPLOAD_DIR = os.path.abspath(
    os.path.join(
        os.path.dirname(__file__),
        "..",
        "..",
        "uploads",
        "resumes",
    )
)


# ============================================================
# JSON UTILITIES
# ============================================================

def _safe_json_loads(
    value: Optional[str],
    default=None,
):

    if not value:
        return default

    try:
        return json.loads(value)

    except (ValueError, TypeError):
        return default


def _json_default(value):

    # Support NumPy values returned by ML models.

    if hasattr(value, "item"):
        return value.item()

    if hasattr(value, "tolist"):
        return value.tolist()

    if hasattr(value, "isoformat"):
        return value.isoformat()

    raise TypeError(
        f"Unsupported JSON type: {type(value).__name__}"
    )


def _safe_json_dumps(value):

    return json.dumps(
        value,
        default=_json_default,
        ensure_ascii=False,
        allow_nan=False,
    )


# ============================================================
# SAFE RESUME FILE DELETION
# ============================================================

def _safe_delete_resume_file(
    path: Optional[str],
) -> None:

    if not path:
        return

    real_dir = os.path.realpath(
        UPLOAD_DIR
    )

    real_target = os.path.realpath(
        path
    )

    try:

        if (
            os.path.commonpath(
                [real_dir, real_target]
            ) == real_dir
            and os.path.isfile(real_target)
        ):

            os.remove(real_target)

    except (OSError, ValueError):

        logger.warning(
            "Unable to delete expired resume file."
        )


# ============================================================
# RETENTION MANAGEMENT
# ============================================================

def purge_expired_applications_db(
    db: Session,
    days: Optional[int] = None,
    actor: Optional[User] = None,
) -> tuple[int, List[int]]:

    cfg = get_runtime_settings(db)

    retention_days = (
        days
        if days is not None
        else int(
            cfg.get(
                "retention_days",
                settings.RETENTION_DAYS,
            )
        )
    )

    if retention_days < 0:

        raise ValueError(
            "Retention days cannot be negative."
        )

    cutoff = utcnow() - timedelta(
        days=retention_days
    )

    apps = db.query(Application).all()

    purged_ids: List[int] = []

    files_to_delete = set()

    for app_obj in apps:

        ts = (
            app_obj.updated_at
            or app_obj.created_at
        )

        if ts is None:
            continue

        if ts.tzinfo is None:

            is_expired = (
                ts < cutoff.replace(
                    tzinfo=None
                )
            )

        else:

            is_expired = ts < cutoff

        if not is_expired:
            continue

        if app_obj.resume_path:

            files_to_delete.add(
                app_obj.resume_path
            )

        versions = (
            db.query(ApplicationVersion)
            .filter(
                ApplicationVersion.application_id
                == app_obj.id
            )
            .all()
        )

        for version in versions:

            if version.resume_path:

                files_to_delete.add(
                    version.resume_path
                )

        purged_ids.append(
            app_obj.id
        )

        db.delete(app_obj)

    if purged_ids or actor is not None:

        log_audit(
            db,
            action="retention_purge",
            actor=actor,
            target_type="retention",
            details={
                "retention_days": retention_days,
                "purged_count": len(purged_ids),
            },
        )

    db.commit()

    # Delete files only after the database
    # transaction has succeeded.

    for path in files_to_delete:

        _safe_delete_resume_file(path)

    return retention_days, purged_ids


# ============================================================
# STUCK ANALYSIS DETECTION
# ============================================================

def _is_stuck(
    analysis: AnalysisResult,
) -> bool:

    if analysis.analysis_state not in (
        "pending",
        "running",
    ):

        return False

    ref_time = (
        analysis.started_at
        or analysis.queued_at
    )

    if ref_time is None:
        return True

    now = utcnow()

    if ref_time.tzinfo is None:

        now = now.replace(
            tzinfo=None
        )

    return (
        now - ref_time
    ) > timedelta(
        minutes=settings.STUCK_PENDING_MINUTES
    )


def reset_stuck_analyses(
    db: Session,
) -> int:

    stale = (
        db.query(AnalysisResult)
        .filter(
            AnalysisResult.analysis_state.in_(
                ["pending", "running"]
            )
        )
        .all()
    )

    count = 0

    for item in stale:

        if not _is_stuck(item):
            continue

        previous_state = item.analysis_state

        updated_count = (
            db.query(AnalysisResult)
            .filter(
                AnalysisResult.id == item.id,
                AnalysisResult.analysis_state == previous_state,
                AnalysisResult.queued_at == item.queued_at,
                AnalysisResult.started_at == item.started_at,
                AnalysisResult.completed_at == item.completed_at,
            )
            .update(
                {
                    AnalysisResult.analysis_state: "failed",
                    AnalysisResult.error: (
                        f"Reset after exceeding "
                        f"{settings.STUCK_PENDING_MINUTES} "
                        f"minutes in {previous_state} state"
                    ),
                    AnalysisResult.completed_at: utcnow(),
                },
                synchronize_session=False,
            )
        )

        count += updated_count

    if count:
        db.commit()

    return count


# ============================================================
# ANALYSIS QUEUE
# ============================================================

def queue_application_analysis(
    db: Session,
    application_id: int,
    force: bool = False,
) -> tuple[AnalysisResult, bool]:

    existing = (
        db.query(AnalysisResult)
        .filter(
            AnalysisResult.application_id
            == application_id
        )
        .first()
    )

    if existing:

        # Avoid starting duplicate active analyses.

        if (
            existing.analysis_state
            in ("pending", "running")
            and not _is_stuck(existing)
        ):

            return existing, False

        updated_count = (
            db.query(AnalysisResult)
            .filter(
                AnalysisResult.id == existing.id,
                AnalysisResult.analysis_state == existing.analysis_state,
                AnalysisResult.queued_at == existing.queued_at,
                AnalysisResult.started_at == existing.started_at,
                AnalysisResult.completed_at == existing.completed_at,
            )
            .update(
                {
                    AnalysisResult.analysis_state: "pending",
                    AnalysisResult.error: None,
                    AnalysisResult.queued_at: utcnow(),
                    AnalysisResult.started_at: None,
                    AnalysisResult.completed_at: None,
                },
                synchronize_session=False,
            )
        )

        if updated_count != 1:
            db.rollback()
            db.refresh(existing)
            return existing, False

        db.commit()
        db.refresh(existing)

        return existing, True

    record = AnalysisResult(
        application_id=application_id,
        analysis_state="pending",
        queued_at=utcnow(),
    )

    from sqlalchemy.exc import IntegrityError

    db.add(record)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()

        existing = (
            db.query(AnalysisResult)
            .filter(
                AnalysisResult.application_id == application_id
            )
            .first()
        )

        if existing is None:
            raise

        return existing, False

    db.refresh(record)

    return record, True


# ============================================================
# SKILL DIAGNOSTICS
# ============================================================

def _build_skill_diagnostics(
    skill_breakdown: Dict[str, Any],
) -> Dict[str, Any]:

    evidence = (
        skill_breakdown.get(
            "skill_evidence",
            [],
        )
        or []
    )

    exact_matches = []

    alias_matches = []

    related_matches = []

    practical_matches = []

    basic_knowledge_matches = []

    learning_matches = []

    partial_matches = []

    missing_matches = []

    for item in evidence:

        name = item.get(
            "required_skill",
            item.get("skill", ""),
        )

        match_type = item.get(
            "match_type",
            "missing",
        )

        context_type = item.get(
            "context_type",
            "missing",
        )

        status = item.get(
            "status",
            "missing",
        )

        entry = {
            "skill": name,
            "score": item.get(
                "score_percent",
                0.0,
            ),
            "must_have": item.get(
                "must_have",
                False,
            ),
            "matched_term": item.get(
                "matched_term"
            ),
            "related_skill": item.get(
                "related_skill"
            ),
            "evidence": item.get(
                "evidence"
            ),
            "section": item.get(
                "section"
            ),
        }

        if match_type == "exact":

            exact_matches.append(entry)

        elif match_type == "alias":

            alias_matches.append(entry)

        elif match_type == "related":

            related_matches.append(entry)

        if context_type in {
            "practical_evidence",
            "experience_or_project",
        }:

            practical_matches.append(entry)

        elif context_type == "basic_knowledge":

            basic_knowledge_matches.append(entry)

        elif context_type == "learning":

            learning_matches.append(entry)

        if status == "partial":

            partial_matches.append(entry)

        elif status == "missing":

            missing_matches.append(entry)

    return {
        "exact_matches": exact_matches,

        "alias_matches": alias_matches,

        "related_matches": related_matches,

        "practical_matches": practical_matches,

        "basic_knowledge_matches": (
            basic_knowledge_matches
        ),

        "learning_matches": learning_matches,

        "partial_matches": partial_matches,

        "missing_matches": missing_matches,

        "exact_match_count": len(
            exact_matches
        ),

        "alias_match_count": len(
            alias_matches
        ),

        "related_match_count": len(
            related_matches
        ),

        "practical_match_count": len(
            practical_matches
        ),

        "partial_match_count": len(
            partial_matches
        ),

        "missing_match_count": len(
            missing_matches
        ),

        "weighted_must_have_coverage": (
            skill_breakdown.get(
                "weighted_must_have_coverage",
                skill_breakdown.get(
                    "must_have_coverage",
                    0.0,
                ),
            )
        ),

        "total_required_skills": (
            skill_breakdown.get(
                "total_required_skills",
                len(evidence),
            )
        ),

        "total_detected_skills": (
            skill_breakdown.get(
                "total_detected_skills",
                len(
                    skill_breakdown.get(
                        "detected_resume_skills",
                        [],
                    )
                ),
            )
        ),
    }


# ============================================================
# REQUIREMENT DIAGNOSTICS
# ============================================================

def _build_requirement_diagnostics(
    requirements: List[Dict[str, Any]],
) -> Dict[str, Any]:

    strong = []

    partial = []

    gaps = []

    for requirement in requirements:

        entry = {
            "requirement": requirement.get(
                "requirement",
                "",
            ),

            "score": round(
                float(
                    requirement.get(
                        "score",
                        0.0,
                    )
                ) * 100,
                2,
            ),

            "components": requirement.get(
                "components",
                {},
            ),
        }

        label = requirement.get(
            "label",
            "gap",
        )

        if label == "strong":

            strong.append(entry)

        elif label == "partial":

            partial.append(entry)

        else:

            gaps.append(entry)

    total = len(requirements)

    return {
        "total_requirements": total,

        "strong_count": len(strong),

        "partial_count": len(partial),

        "gap_count": len(gaps),

        "strong_requirements": strong,

        "partial_requirements": partial,

        "missing_requirements": gaps,

        "strong_requirement_coverage": (
            round(
                len(strong) / total * 100,
                2,
            )
            if total
            else 0.0
        ),
    }


# ============================================================
# FLAG DEDUPLICATION
# ============================================================

def _deduplicate_flags(
    flags: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:

    result = []

    seen = set()

    for flag in flags:

        key = (
            flag.get("code"),
            flag.get("reason"),
        )

        if key in seen:
            continue

        seen.add(key)

        result.append(flag)

    return result


# ============================================================
# MAIN APPLICATION ANALYSIS
# ============================================================

def run_application_analysis(
    application_id: int,
    hidden_findings: Optional[List[str]] = None,
    db: Optional[Session] = None,
) -> None:

    owns_session = db is None

    session = (
        db
        if db is not None
        else SessionLocal()
    )

    total_start = time.perf_counter()

    timings = {}
    claim_started_at = None

    try:

        # ----------------------------------------------------
        # STEP 1: LOAD APPLICATION
        # ----------------------------------------------------

        app_row = (
            session.query(Application)
            .filter(
                Application.id
                == application_id
            )
            .first()
        )

        if not app_row:

            return

        record = (
            session.query(AnalysisResult)
            .filter(
                AnalysisResult.application_id
                == application_id
            )
            .first()
        )

        if not record:

            record = AnalysisResult(
                application_id=application_id,
                analysis_state="pending",
                queued_at=utcnow(),
            )

            from sqlalchemy.exc import IntegrityError

            session.add(record)

            try:
                session.commit()
            except IntegrityError:
                session.rollback()

                record = (
                    session.query(AnalysisResult)
                    .filter(
                        AnalysisResult.application_id == application_id
                    )
                    .first()
                )

                if record is None:
                    raise

            session.refresh(record)

        # Atomically claim the pending analysis.
        claim_time = utcnow()

        claimed = (
            session.query(AnalysisResult)
            .filter(
                AnalysisResult.application_id == application_id,
                AnalysisResult.analysis_state == "pending",
            )
            .update(
                {
                    AnalysisResult.analysis_state: "running",
                    AnalysisResult.started_at: claim_time,
                    AnalysisResult.completed_at: None,
                    AnalysisResult.error: None,
                },
                synchronize_session=False,
            )
        )

        if claimed != 1:
            session.rollback()
            return

        session.commit()
        claim_started_at = claim_time
        session.refresh(record)

        # ----------------------------------------------------
        # STEP 2: LOAD JOB AND CANDIDATE
        # ----------------------------------------------------

        job = (
            session.query(Job)
            .filter(
                Job.id == app_row.job_id
            )
            .first()
        )

        if not job:

            raise ValueError(
                f"Job {app_row.job_id} not found"
            )

        candidate = (
            session.query(User)
            .filter(
                User.id == app_row.candidate_id
            )
            .first()
        )

        account_name = (
            candidate.email
            if candidate
            else ""
        )

        # ----------------------------------------------------
        # STEP 3: PRIVACY AND MASKING
        # ----------------------------------------------------

        masking_start = time.perf_counter()

        masked_text = (
            app_row.masked_text
            or ""
        )

        if not masked_text and app_row.resume_text:

            _, masked_text = mask_personal_data(
                app_row.resume_text,
                account_name=account_name,
            )

            app_row.masked_text = masked_text

            session.add(app_row)

        if not masked_text.strip():

            raise ValueError(
                "Resume contains no analyzable text."
            )

        if not (job.private_jd or "").strip():

            raise ValueError(
                "Job description contains no analyzable text."
            )

        timings["masking_seconds"] = round(
            time.perf_counter()
            - masking_start,
            4,
        )

        # ----------------------------------------------------
        # STEP 4: PRESERVE HIDDEN TEXT FINDINGS
        # ----------------------------------------------------

        if hidden_findings is not None:

            persisted_hidden = list(
                hidden_findings
            )

        else:

            previous_details = (
                _safe_json_loads(
                    record.details,
                    {},
                )
                or {}
            )

            persisted_hidden = (
                previous_details.get(
                    "hidden_text_findings",
                    [],
                )
                or []
            )

        # ----------------------------------------------------
        # STEP 5: LOAD JOB SKILLS
        # ----------------------------------------------------

        skill_rows = (
            session.query(JobSkill)
            .filter(
                JobSkill.job_id == job.id
            )
            .all()
        )

        job_skills: List[Dict[str, Any]] = [
            {
                "skill_name": row.skill_name,
                "must_have": bool(
                    row.must_have
                ),
            }
            for row in skill_rows
        ]

        # ----------------------------------------------------
        # STEP 6: LOAD ACTIVE SKILL ENGINE
        # ----------------------------------------------------

        settings_start = time.perf_counter()

        runtime_cfg = dict(
            get_runtime_settings(session)
            or {}
        )

        active_lexicon = get_active_lexicon(
            session
        )

        relationships = (
            load_skill_relationships()
        )

        # Ensure scoring and anti-gaming use
        # the expanded active skill dictionary.

        runtime_cfg["skill_lexicon"] = (
            active_lexicon
        )

        timings["settings_seconds"] = round(
            time.perf_counter()
            - settings_start,
            4,
        )

        # ----------------------------------------------------
        # STEP 7: RUN NLP SCORING
        # ----------------------------------------------------

        scoring_start = time.perf_counter()

        scoring = score_candidate(
            masked_resume=masked_text,

            jd_text=job.private_jd,

            job_skills=job_skills,

            runtime_cfg=runtime_cfg,

            db=session,

            job_id=job.id,
        )

        timings["scoring_seconds"] = round(
            time.perf_counter()
            - scoring_start,
            4,
        )

        skill_breakdown = scoring.get(
            "skill_breakdown",
            {},
        )

        requirement_evidence = scoring.get(
            "requirement_evidence",
            [],
        )

        # ----------------------------------------------------
        # STEP 8: SKILL DIAGNOSTICS
        # ----------------------------------------------------

        skill_diagnostics = (
            _build_skill_diagnostics(
                skill_breakdown
            )
        )

        requirement_diagnostics = (
            _build_requirement_diagnostics(
                requirement_evidence
            )
        )

        # ----------------------------------------------------
        # STEP 9: ANTI-GAMING ANALYSIS
        # ----------------------------------------------------

        flags_start = time.perf_counter()

        flags = detect_anti_gaming_flags(
            resume_text=(
                app_row.resume_text
                or masked_text
            ),

            jd_text=(
                f"{job.public_summary or ''}\n"
                f"{job.private_jd or ''}"
            ),

            hidden_text_findings=(
                persisted_hidden
            ),

            lexicon=active_lexicon,
        ) or []

        missing_must_have = (
            skill_breakdown.get(
                "missing_must_have",
                [],
            )
            or []
        )

        if missing_must_have:

            flags.append(
                {
                    "code": (
                        "missing_must_have_skills"
                    ),

                    "severity": "warning",

                    "reason": (
                        "Insufficient evidence for "
                        "must-have skill(s): "
                        + ", ".join(
                            missing_must_have
                        )
                    ),
                }
            )

        partial_skills = (
            skill_breakdown.get(
                "partial_skills",
                [],
            )
            or []
        )

        if partial_skills:

            flags.append(
                {
                    "code": "partial_skill_matches",

                    "severity": "info",

                    "reason": (
                        "Partial evidence for skill(s): "
                        + ", ".join(
                            partial_skills
                        )
                    ),
                }
            )

        flags = _deduplicate_flags(
            flags
        )

        timings["anti_gaming_seconds"] = round(
            time.perf_counter()
            - flags_start,
            4,
        )

        # ----------------------------------------------------
        # STEP 10: NAMED ENTITY RECOGNITION
        # ----------------------------------------------------

        ner_start = time.perf_counter()

        # Use masked text to avoid persisting
        # unnecessary personal information.

        ner_entities = extract_entities(
            masked_text
        )

        timings["ner_seconds"] = round(
            time.perf_counter()
            - ner_start,
            4,
        )

        # ----------------------------------------------------
        # STEP 11: SIX-FACTOR SCORING DETAILS
        # ----------------------------------------------------

        factors = scoring.get(
            "factors",
            {},
        )

        profile_weights = scoring.get(
            "profile_weights",
            {},
        )

        scoring_profile = scoring.get(
            "candidate_profile",
            "unknown",
        )

        # ----------------------------------------------------
        # STEP 12: PERFORMANCE DIAGNOSTICS
        # ----------------------------------------------------

        timings["total_processing_seconds"] = round(
            time.perf_counter()
            - total_start,
            4,
        )

        model_names = scoring.get(
            "model_names",
            {},
        )

        performance = {
            **timings,

            "requirement_cache_hit": bool(
                scoring.get(
                    "requirement_cache_hit",
                    False,
                )
            ),

            "scorer_backend": model_names.get(
                "backend",
                runtime_cfg.get(
                    "scorer_backend",
                    settings.SCORER_BACKEND,
                ),
            ),

            "lexicon_skill_count": len(
                active_lexicon
            ),

            "relationship_category_count": len(
                relationships
            ),

            "relationship_count": sum(
                len(children)
                for children in (
                    relationships.values()
                )
            ),

            "resume_line_count": len(
                masked_text.splitlines()
            ),

            "requirement_count": len(
                requirement_evidence
            ),
        }

        # ----------------------------------------------------
        # STEP 13: COMPLETE ANALYSIS PAYLOAD
        # ----------------------------------------------------

        details_payload = {

            "analysis_version": ANALYSIS_VERSION,

            # Existing fields

            "skill_breakdown": skill_breakdown,

            "requirement_evidence": (
                requirement_evidence
            ),

            "ner_entities": ner_entities,

            "hidden_text_findings": (
                persisted_hidden
            ),

            "requirement_cache_hit": (
                scoring.get(
                    "requirement_cache_hit",
                    False,
                )
            ),

            # New fields

            "skill_diagnostics": (
                skill_diagnostics
            ),

            "requirement_diagnostics": (
                requirement_diagnostics
            ),

            "factors": factors,

            "profile_weights": profile_weights,

            "candidate_profile": scoring_profile,

            "jd_profile": scoring_profile,

            "weighted_must_have_coverage": (
                skill_breakdown.get(
                    "weighted_must_have_coverage",
                    scoring.get(
                        "must_have_coverage",
                        0.0,
                    ),
                )
            ),

            "must_have_ratio": (
                skill_breakdown.get(
                    "must_have_ratio",
                    "0/0",
                )
            ),

            "performance": performance,
        }

        # ----------------------------------------------------
        # STEP 14: SAVE DATABASE RESULT
        # ----------------------------------------------------

        updated_count = (
            session.query(AnalysisResult)
            .filter(
                AnalysisResult.application_id == application_id,
                AnalysisResult.analysis_state == "running",
                AnalysisResult.started_at == claim_started_at,
            )
            .update(
                {
                    AnalysisResult.analysis_state: "done",
                    AnalysisResult.error: None,
                    AnalysisResult.overall_score: float(
                        scoring["overall_score"]
                    ),
                    AnalysisResult.semantic_score: float(
                        scoring["semantic_score"]
                    ),
                    AnalysisResult.skill_coverage: float(
                        scoring["skill_coverage"]
                    ),
                    AnalysisResult.must_have_coverage: float(
                        scoring["must_have_coverage"]
                    ),
                    AnalysisResult.flags: _safe_json_dumps(flags),
                    AnalysisResult.details: _safe_json_dumps(
                        details_payload
                    ),
                    AnalysisResult.model_names: _safe_json_dumps(
                        model_names
                    ),
                    AnalysisResult.completed_at: utcnow(),
                },
                synchronize_session=False,
            )
        )

        if updated_count != 1:
            session.rollback()
            logger.warning(
                "Stale worker result discarded | application_id=%s",
                application_id,
            )
            return

        session.commit()

        # ----------------------------------------------------
        # STEP 15: SAFE PERFORMANCE LOGGING
        # ----------------------------------------------------

        logger.info(
            "Analysis completed | "
            "application_id=%s | "
            "backend=%s | "
            "scoring_time=%.4fs | "
            "processing_time=%.4fs",

            application_id,

            performance["scorer_backend"],

            timings["scoring_seconds"],

            timings["total_processing_seconds"],
        )

    # ========================================================
    # ERROR HANDLING
    # ========================================================

    except Exception as exc:

        session.rollback()

        # Avoid logging resume contents or
        # potentially sensitive exception messages.

        logger.error(
            "Analysis failed | "
            "application_id=%s | "
            "error_type=%s",

            application_id,

            type(exc).__name__,
        )

        try:

            if claim_started_at is None:
                return

            updated_count = (
                session.query(AnalysisResult)
                .filter(
                    AnalysisResult.application_id == application_id,
                    AnalysisResult.analysis_state == "running",
                    AnalysisResult.started_at == claim_started_at,
                )
                .update(
                    {
                        AnalysisResult.analysis_state: "failed",
                        AnalysisResult.error: (
                            f"Analysis failed: {type(exc).__name__}"
                        ),
                        AnalysisResult.completed_at: utcnow(),
                    },
                    synchronize_session=False,
                )
            )

            if updated_count != 1:
                session.rollback()
                logger.warning(
                    "Stale worker failure discarded | application_id=%s",
                    application_id,
                )
                return

            session.commit()

        except Exception:

            session.rollback()

            logger.error(
                "Unable to persist failed analysis state."
            )

    finally:

        if owns_session:

            session.close()


# ============================================================
# BATCH ANALYSIS
# ============================================================

def run_batch_analysis(
    application_ids: List[int],
) -> None:

    unique_ids = list(
        dict.fromkeys(
            application_ids
        )
    )

    batch_start = time.perf_counter()

    logger.info(
        "Batch analysis started | applications=%s",
        len(unique_ids),
    )

    for app_id in unique_ids:

        try:

            run_application_analysis(
                app_id
            )

        except Exception:

            logger.error(
                "Batch item failed | application_id=%s",
                app_id,
            )

    elapsed = round(
        time.perf_counter()
        - batch_start,
        4,
    )

    logger.info(
        "Batch analysis completed | "
        "applications=%s | elapsed=%.4fs",

        len(unique_ids),

        elapsed,
    )