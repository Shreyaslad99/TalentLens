import json
import os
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
from backend.app.services.antigaming import detect_anti_gaming_flags
from backend.app.services.audit import log_audit
from backend.app.services.masking import mask_personal_data
from backend.app.services.ner import extract_entities
from backend.app.services.scoring import score_candidate
from backend.app.services.settings_service import get_runtime_settings

UPLOAD_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "uploads", "resumes"))


def _safe_delete_resume_file(path: Optional[str]) -> None:
    if not path:
        return
    real_dir = os.path.realpath(UPLOAD_DIR)
    real_target = os.path.realpath(path)
    try:
        if os.path.commonpath([real_dir, real_target]) == real_dir and os.path.isfile(real_target):
            os.remove(real_target)
    except OSError:
        pass


def purge_expired_applications_db(
    db: Session,
    days: Optional[int] = None,
    actor: Optional[User] = None,
) -> tuple[int, List[int]]:
    """Delete applications older than retention_days along with their uploaded files."""
    cfg = get_runtime_settings(db)
    retention_days = days if days is not None else int(cfg.get("retention_days", settings.RETENTION_DAYS))
    cutoff = utcnow() - timedelta(days=retention_days)
    apps = db.query(Application).all()
    purged_ids: List[int] = []

    for app_obj in apps:
        ts = app_obj.updated_at or app_obj.created_at
        is_expired = (ts < cutoff.replace(tzinfo=None)) if ts.tzinfo is None else (ts < cutoff)
        if is_expired:
            _safe_delete_resume_file(app_obj.resume_path)
            for v in db.query(ApplicationVersion).filter(ApplicationVersion.application_id == app_obj.id).all():
                _safe_delete_resume_file(v.resume_path)
            purged_ids.append(app_obj.id)
            db.delete(app_obj)

    if purged_ids or actor is not None:
        log_audit(
            db,
            action="retention_purge",
            actor=actor,
            target_type="retention",
            details={"retention_days": retention_days, "purged_count": len(purged_ids)},
        )
    db.commit()
    return retention_days, purged_ids


def _is_stuck(analysis: AnalysisResult) -> bool:
    """Return True if a pending/running analysis exceeded STUCK_PENDING_MINUTES."""
    if analysis.analysis_state not in ("pending", "running"):
        return False
    ref_time = analysis.started_at or analysis.queued_at
    if ref_time is None:
        return True
    if ref_time.tzinfo is None:
        now_naive = utcnow().replace(tzinfo=None)
        return (now_naive - ref_time) > timedelta(minutes=settings.STUCK_PENDING_MINUTES)
    return (utcnow() - ref_time) > timedelta(minutes=settings.STUCK_PENDING_MINUTES)


def reset_stuck_analyses(db: Session) -> int:
    """Reset any stuck pending/running analyses to failed so they can be re-queued."""
    stale = (
        db.query(AnalysisResult)
        .filter(AnalysisResult.analysis_state.in_(["pending", "running"]))
        .all()
    )
    count = 0
    for item in stale:
        if _is_stuck(item):
            item.analysis_state = "failed"
            item.error = f"Reset after exceeding {settings.STUCK_PENDING_MINUTES} minutes in {item.analysis_state} state"
            item.completed_at = utcnow()
            count += 1
    if count:
        db.commit()
    return count


def queue_application_analysis(
    db: Session,
    application_id: int,
    force: bool = False,
) -> tuple[AnalysisResult, bool]:
    """Queue an application for analysis without creating duplicate pending/running work."""
    existing = (
        db.query(AnalysisResult)
        .filter(AnalysisResult.application_id == application_id)
        .first()
    )
    if existing:
        if existing.analysis_state in ("pending", "running") and not _is_stuck(existing) and not force:
            return existing, False
        existing.analysis_state = "pending"
        existing.error = None
        existing.queued_at = utcnow()
        existing.started_at = None
        existing.completed_at = None
        db.add(existing)
        db.commit()
        db.refresh(existing)
        return existing, True

    record = AnalysisResult(
        application_id=application_id,
        analysis_state="pending",
        queued_at=utcnow(),
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record, True


def run_application_analysis(
    application_id: int,
    hidden_findings: Optional[List[str]] = None,
    db: Optional[Session] = None,
) -> None:
    """Execute analysis for one application safely; failures mark failed without raising."""
    owns_session = db is None
    session = db or SessionLocal()
    try:
        app_row = session.query(Application).filter(Application.id == application_id).first()
        if not app_row:
            return
        record = (
            session.query(AnalysisResult)
            .filter(AnalysisResult.application_id == application_id)
            .first()
        )
        if not record:
            record = AnalysisResult(application_id=application_id, analysis_state="pending", queued_at=utcnow())
            session.add(record)
            session.commit()
            session.refresh(record)

        record.analysis_state = "running"
        record.started_at = utcnow()
        record.error = None
        session.commit()

        job = session.query(Job).filter(Job.id == app_row.job_id).first()
        if not job:
            raise ValueError(f"Job {app_row.job_id} not found")

        candidate = session.query(User).filter(User.id == app_row.candidate_id).first()
        account_name = candidate.email if candidate else ""

        masked_text = app_row.masked_text or ""
        if not masked_text and app_row.resume_text:
            _, masked_text = mask_personal_data(app_row.resume_text, account_name=account_name)
            app_row.masked_text = masked_text
            session.add(app_row)

        persisted_hidden = list(hidden_findings or [])
        if not persisted_hidden and record.details:
            try:
                prev = json.loads(record.details)
                persisted_hidden = prev.get("hidden_text_findings", []) or []
            except Exception:
                persisted_hidden = []

        skill_rows = session.query(JobSkill).filter(JobSkill.job_id == job.id).all()
        job_skills: List[Dict[str, Any]] = [
            {"skill_name": s.skill_name, "must_have": bool(s.must_have)} for s in skill_rows
        ]

        runtime_cfg = get_runtime_settings(session)
        scoring = score_candidate(
            masked_resume=masked_text,
            jd_text=job.private_jd,
            job_skills=job_skills,
            runtime_cfg=runtime_cfg,
            db=session,
            job_id=job.id,
        )

        flags = detect_anti_gaming_flags(
            resume_text=app_row.resume_text or masked_text,
            jd_text=f"{job.public_summary}\n{job.private_jd}",
            hidden_text_findings=persisted_hidden,
            lexicon=runtime_cfg.get("skill_lexicon"),
        )
        if scoring["skill_breakdown"]["has_missing_must_have"]:
            missing_mh = scoring["skill_breakdown"]["missing_must_have"]
            flags.append(
                {
                    "code": "missing_must_have_skills",
                    "severity": "warning",
                    "reason": "Missing must-have skill(s): " + ", ".join(missing_mh),
                }
            )

        ner_entities = extract_entities(app_row.resume_text or masked_text)

        details_payload = {
            "skill_breakdown": scoring["skill_breakdown"],
            "requirement_evidence": scoring["requirement_evidence"],
            "ner_entities": ner_entities,
            "hidden_text_findings": persisted_hidden,
            "requirement_cache_hit": scoring.get("requirement_cache_hit", False),
        }

        record.analysis_state = "done"
        record.error = None
        record.overall_score = scoring["overall_score"]
        record.semantic_score = scoring["semantic_score"]
        record.skill_coverage = scoring["skill_coverage"]
        record.must_have_coverage = scoring["must_have_coverage"]
        record.flags = json.dumps(flags)
        record.details = json.dumps(details_payload)
        record.model_names = json.dumps(scoring["model_names"])
        record.completed_at = utcnow()
        session.add(record)
        session.commit()
    except Exception as exc:
        session.rollback()
        record = (
            session.query(AnalysisResult)
            .filter(AnalysisResult.application_id == application_id)
            .first()
        )
        if record:
            record.analysis_state = "failed"
            record.error = str(exc)
            record.completed_at = utcnow()
            session.add(record)
            session.commit()
    finally:
        if owns_session:
            session.close()


def run_batch_analysis(application_ids: List[int]) -> None:
    """Run analysis sequentially in background; one failure never blocks the rest."""
    for app_id in application_ids:
        run_application_analysis(app_id)
