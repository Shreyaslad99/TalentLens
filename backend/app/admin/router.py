import csv
import io
import json
import os
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import asc, case, desc
from sqlalchemy.orm import Session

from backend.app.auth.utils import require_admin
from backend.app.db import get_db
from backend.app.models import (
    AnalysisResult,
    Application,
    ApplicationVersion,
    AuditLog,
    Job,
    StatusHistory,
    User,
)
from backend.app.services.analysis import (
    UPLOAD_DIR,
    _safe_delete_resume_file,
    purge_expired_applications_db,
    queue_application_analysis,
    run_batch_analysis,
)
from backend.app.services.audit import log_audit
from backend.app.services.settings_service import get_runtime_settings, update_runtime_settings

router = APIRouter()

HUMAN_DECISION_NOTICE = (
    "Human recruiter makes the final hiring decision; automated scores and flags are advisory only and never auto-reject."
)

ALLOW_SORT_FIELDS = {
    "overall_score": AnalysisResult.overall_score,
    "semantic_score": AnalysisResult.semantic_score,
    "skill_coverage": AnalysisResult.skill_coverage,
    "must_have_coverage": AnalysisResult.must_have_coverage,
    "created_at": Application.created_at,
    "status": Application.status,
}


class AnalyzeRequest(BaseModel):
    application_ids: Optional[List[int]] = None
    force: bool = False


class CompareRequest(BaseModel):
    application_ids: List[int] = Field(min_length=2, max_length=3)

    @field_validator("application_ids")
    @classmethod
    def check_unique(cls, v: List[int]) -> List[int]:
        if len(set(v)) != len(v):
            raise ValueError("Duplicate application_ids are not allowed")
        return v


class SettingsUpdateRequest(BaseModel):
    semantic_weight: Optional[float] = Field(default=None, ge=0.0, le=10.0)
    skill_weight: Optional[float] = Field(default=None, ge=0.0, le=10.0)
    must_have_weight: Optional[float] = Field(default=None, ge=0.1, le=20.0)
    nice_to_have_weight: Optional[float] = Field(default=None, ge=0.1, le=20.0)
    strong_threshold: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    partial_threshold: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    model_tier: Optional[str] = None
    retention_days: Optional[int] = Field(default=None, ge=1, le=3650)
    skill_lexicon: Optional[Dict[str, List[str]]] = None
    # Requirement-level blend: reranker / embedding / skills (default 35/30/35)
    requirement_weights: Optional[Dict[str, float]] = None
    # Per-profile factor weights: internship / fresher / experienced
    profile_weights: Optional[Dict[str, Dict[str, float]]] = None

    @field_validator("model_tier")
    @classmethod
    def validate_tier(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and v not in ("light", "balanced", "max"):
            raise ValueError("model_tier must be one of: light, balanced, max")
        return v

    @field_validator("requirement_weights")
    @classmethod
    def validate_requirement_weights(cls, v):
        if v is None:
            return v
        allowed = {"reranker", "embedding", "skills"}
        if set(v) - allowed:
            raise ValueError(f"requirement_weights keys must be: {sorted(allowed)}")
        if any((not isinstance(x, (int, float))) or x < 0 for x in v.values()):
            raise ValueError("requirement_weights values must be non-negative numbers")
        if sum(v.values()) <= 0:
            raise ValueError("requirement_weights must not sum to zero")
        return v

    @field_validator("profile_weights")
    @classmethod
    def validate_profile_weights(cls, v):
        if v is None:
            return v
        allowed_profiles = {"internship", "fresher", "experienced"}
        allowed_factors = {
            "technical_skills", "semantic_relevance", "practical_experience",
            "projects", "education", "certifications",
        }
        if set(v) - allowed_profiles:
            raise ValueError(f"profile_weights profiles must be: {sorted(allowed_profiles)}")
        for profile, factors in v.items():
            if not isinstance(factors, dict):
                raise ValueError(f"profile_weights[{profile}] must be a factor->weight map")
            if set(factors) - allowed_factors:
                raise ValueError(f"profile_weights[{profile}] unknown factors: {sorted(set(factors) - allowed_factors)}")
            if any((not isinstance(x, (int, float))) or x < 0 for x in factors.values()):
                raise ValueError(f"profile_weights[{profile}] values must be non-negative numbers")
        return v


def _safe_json_loads(raw: Optional[str], default: Any) -> Any:
    if not raw:
        return default
    try:
        return json.loads(raw)
    except Exception:
        return default


def _sanitize_csv_cell(value: Any) -> str:
    """Prevent CSV formula injection (=, +, -, @, tab, CR)."""
    if value is None:
        return ""
    s = str(value)
    if s and (s[0] in ("=", "+", "-", "@", "\t", "\r") or s.lstrip()[:1] in ("=", "+", "-", "@")):
        return "'" + s
    return s


def _query_ranked_rows(
    db: Session,
    job_id: int,
    sort_by: str,
    sort_dir: str,
    status_filter: Optional[str],
    analysis_state: Optional[str],
    min_score: Optional[float],
    max_score: Optional[float],
    flagged_only: bool,
    missing_must_have_only: bool,
    search: Optional[str],
) -> List[Dict[str, Any]]:
    if sort_by not in ALLOW_SORT_FIELDS:
        raise HTTPException(
            status_code=422,
            detail=f"Invalid sort_by field '{sort_by}'. Allowed: {sorted(ALLOW_SORT_FIELDS)}",
        )
    if sort_dir not in ("asc", "desc"):
        raise HTTPException(
            status_code=422,
            detail="sort_dir must be 'asc' or 'desc'",
        )


    query = (
        db.query(Application, User, AnalysisResult)
        .join(User, Application.candidate_id == User.id)
        .outerjoin(AnalysisResult, AnalysisResult.application_id == Application.id)
        .filter(Application.job_id == job_id)
    )

    if status_filter:
        query = query.filter(Application.status == status_filter)
    if analysis_state:
        query = query.filter(AnalysisResult.analysis_state == analysis_state)
    if min_score is not None:
        query = query.filter(AnalysisResult.overall_score >= min_score)
    if max_score is not None:
        query = query.filter(AnalysisResult.overall_score <= max_score)
    if search:
        like_term = f"%{search.strip()}%"
        query = query.filter(
            (User.email.ilike(like_term)) | (Application.original_filename.ilike(like_term))
        )

    unfinished_last = case((AnalysisResult.analysis_state == "done", 0), else_=1)
    sort_col = ALLOW_SORT_FIELDS[sort_by]
    order_expr = asc(sort_col) if sort_dir == "asc" else desc(sort_col)
    rows = query.order_by(unfinished_last.asc(), order_expr, Application.id.asc()).all()

    items: List[Dict[str, Any]] = []
    done_rank = 0
    for app_obj, user_obj, analysis in rows:
        flags = _safe_json_loads(analysis.flags if analysis else None, [])
        state = analysis.analysis_state if analysis else "unscheduled"
        details = _safe_json_loads(analysis.details if analysis else None, {})
        skill_breakdown = details.get("skill_breakdown", {}) if state == "done" else {}
        missing_mh = skill_breakdown.get("missing_must_have", [])

        if flagged_only and not flags:
            continue
        if missing_must_have_only and not missing_mh:
            continue

        if state == "done":
            done_rank += 1
            rank_val: Optional[int] = done_rank
        else:
            rank_val = None

        items.append(
            {
                "rank": rank_val,
                "application_id": app_obj.id,
                "job_id": app_obj.job_id,
                "candidate_id": user_obj.id,
                "candidate_email": user_obj.email,
                "status": app_obj.status,
                "original_filename": app_obj.original_filename,
                "text_quality": app_obj.text_quality,
                "analysis_state": state,
                "overall_score": analysis.overall_score if (analysis and state == "done") else None,
                "semantic_score": analysis.semantic_score if (analysis and state == "done") else None,
                "skill_coverage": analysis.skill_coverage if (analysis and state == "done") else None,
                "must_have_coverage": analysis.must_have_coverage if (analysis and state == "done") else None,
                "must_have_ratio": skill_breakdown.get("must_have_ratio"),
                "matched_skills": skill_breakdown.get("matched_skills", []),
                "missing_must_have": missing_mh,
                "flags": flags,
                "created_at": app_obj.created_at,
                "updated_at": app_obj.updated_at,
            }
        )
    return items


@router.get("/jobs/{job_id}/ranked", response_model=dict)
def get_ranked_candidates(
    job_id: int,
    sort_by: str = Query(default="overall_score"),
    sort_dir: str = Query(default="desc"),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    analysis_state: Optional[str] = Query(default=None),
    min_score: Optional[float] = Query(default=None, ge=0.0, le=100.0),
    max_score: Optional[float] = Query(default=None, ge=0.0, le=100.0),
    flagged_only: bool = Query(default=False),
    missing_must_have_only: bool = Query(default=False),
    search: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Admin ranked candidate table with validated sorting, filtering, pagination, and unfinished-last ordering."""
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    all_items = _query_ranked_rows(
        db=db,
        job_id=job_id,
        sort_by=sort_by,
        sort_dir=sort_dir,
        status_filter=status_filter,
        analysis_state=analysis_state,
        min_score=min_score,
        max_score=max_score,
        flagged_only=flagged_only,
        missing_must_have_only=missing_must_have_only,
        search=search,
    )
    total = len(all_items)
    start = (page - 1) * page_size
    paged = all_items[start : start + page_size]
    return {
        "job_id": job_id,
        "job_title": job.title,
        "decision_policy": HUMAN_DECISION_NOTICE,
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": paged,
    }


@router.get("/jobs/{job_id}/export.csv")
def export_ranked_csv(
    job_id: int,
    sort_by: str = Query(default="overall_score"),
    sort_dir: str = Query(default="desc"),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    analysis_state: Optional[str] = Query(default=None),
    min_score: Optional[float] = Query(default=None, ge=0.0, le=100.0),
    max_score: Optional[float] = Query(default=None, ge=0.0, le=100.0),
    flagged_only: bool = Query(default=False),
    missing_must_have_only: bool = Query(default=False),
    search: Optional[str] = Query(default=None),
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Export ranked candidates as UTF-8 BOM CSV with formula-injection protection."""
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    rows = _query_ranked_rows(
        db=db,
        job_id=job_id,
        sort_by=sort_by,
        sort_dir=sort_dir,
        status_filter=status_filter,
        analysis_state=analysis_state,
        min_score=min_score,
        max_score=max_score,
        flagged_only=flagged_only,
        missing_must_have_only=missing_must_have_only,
        search=search,
    )

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "rank",
            "email",
            "overall",
            "semantic",
            "skill_coverage",
            "must_have_coverage",
            "flags",
            "status",
            "applied_date",
        ]
    )
    for item in rows:
        flag_codes = "; ".join(f"{f.get('code')}: {f.get('reason')}" for f in item["flags"])
        mh_display = item["must_have_ratio"] or item["must_have_coverage"]
        writer.writerow(
            [
                _sanitize_csv_cell(item["rank"]),
                _sanitize_csv_cell(item["candidate_email"]),
                _sanitize_csv_cell(item["overall_score"]),
                _sanitize_csv_cell(item["semantic_score"]),
                _sanitize_csv_cell(item["skill_coverage"]),
                _sanitize_csv_cell(mh_display),
                _sanitize_csv_cell(flag_codes),
                _sanitize_csv_cell(item["status"]),
                _sanitize_csv_cell(item["created_at"]),
            ]
        )

    csv_bytes = ("\ufeff" + buf.getvalue()).encode("utf-8")
    log_audit(db, action="csv_exported", actor=current_user, target_type="job", target_id=job_id)
    db.commit()
    return StreamingResponse(
        iter([csv_bytes]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="job_{job_id}_candidates.csv"'},
    )


@router.get("/applications/{application_id}", response_model=dict)
def get_application_detail(
    application_id: int,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Admin candidate detail: skill gaps, evidence, scores, flags, masked & original text, NER entities."""
    app_obj = db.query(Application).filter(Application.id == application_id).first()
    if not app_obj:
        raise HTTPException(status_code=404, detail="Application not found")

    candidate = db.query(User).filter(User.id == app_obj.candidate_id).first()
    analysis = db.query(AnalysisResult).filter(AnalysisResult.application_id == application_id).first()
    histories = (
        db.query(StatusHistory)
        .filter(StatusHistory.application_id == application_id)
        .order_by(StatusHistory.changed_at.asc(), StatusHistory.id.asc())
        .all()
    )
    versions = (
        db.query(ApplicationVersion)
        .filter(ApplicationVersion.application_id == application_id)
        .order_by(ApplicationVersion.id.asc())
        .all()
    )

    state = analysis.analysis_state if analysis else "unscheduled"
    is_done = state == "done"
    details = _safe_json_loads(analysis.details if analysis else None, {})
    flags = _safe_json_loads(analysis.flags if analysis else None, [])
    model_names = _safe_json_loads(analysis.model_names if analysis else None, {})
    skill_breakdown = details.get("skill_breakdown", {})

    return {
        "application_id": app_obj.id,
        "job_id": app_obj.job_id,
        "job_title": app_obj.job.title if app_obj.job else None,
        "candidate_id": app_obj.candidate_id,
        "candidate_email": candidate.email if candidate else None,
        "status": app_obj.status,
        "original_filename": app_obj.original_filename,
        "text_quality": app_obj.text_quality,
        "masked_text": app_obj.masked_text,
        "resume_text": app_obj.resume_text,
        "decision_policy": HUMAN_DECISION_NOTICE,
        "created_at": app_obj.created_at,
        "updated_at": app_obj.updated_at,
        "analysis_state": state,
        "error": analysis.error if analysis else None,
        "overall_score": analysis.overall_score if (analysis and is_done) else None,
        "semantic_score": analysis.semantic_score if (analysis and is_done) else None,
        "skill_coverage": analysis.skill_coverage if (analysis and is_done) else None,
        "must_have_coverage": analysis.must_have_coverage if (analysis and is_done) else None,
        "must_have_ratio": skill_breakdown.get("must_have_ratio") if is_done else None,
        "skill_breakdown": skill_breakdown if is_done else {},
        "requirement_evidence": details.get("requirement_evidence", []) if is_done else [],
        "ner_entities": details.get("ner_entities", {"employers": [], "locations": [], "enabled": False}),
        "flags": flags,
        "model_names": model_names,
        "status_history": [
            {
                "old_status": h.old_status,
                "new_status": h.new_status,
                "changed_at": h.changed_at,
            }
            for h in histories
        ],
        "versions": [
            {
                "id": v.id,
                "original_filename": v.original_filename,
                "uploaded_at": v.created_at,
            }
            for v in versions
        ],
    }


@router.get("/applications/{application_id}/resume")
def download_application_resume(
    application_id: int,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Admin-only safe resume download ensuring path stays strictly within UPLOAD_DIR."""
    app_obj = db.query(Application).filter(Application.id == application_id).first()
    if not app_obj or not app_obj.resume_path:
        raise HTTPException(status_code=404, detail="Resume file not found")

    real_dir = os.path.realpath(UPLOAD_DIR)
    real_file = os.path.realpath(app_obj.resume_path)
    try:
        inside = os.path.commonpath([real_dir, real_file]) == real_dir
    except ValueError:
        inside = False

    if not inside:
        raise HTTPException(status_code=403, detail="Unsafe resume file path")
    if not os.path.isfile(real_file):
        raise HTTPException(status_code=404, detail="Resume file missing on disk")

    safe_name = os.path.basename(app_obj.original_filename or os.path.basename(real_file))
    return FileResponse(real_file, filename=safe_name, media_type="application/octet-stream")


@router.post("/jobs/{job_id}/analyze", response_model=dict)
def analyze_job_applications(
    job_id: int,
    req: AnalyzeRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Queue background analysis for all or selected applications of a job."""
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")


    if req.application_ids is not None:
        if len(req.application_ids) == 0:
            raise HTTPException(status_code=400, detail="application_ids cannot be empty")
        apps = db.query(Application).filter(Application.id.in_(req.application_ids)).all()
        found_map = {a.id: a for a in apps}
        missing = [aid for aid in req.application_ids if aid not in found_map]
        if missing:
            raise HTTPException(status_code=404, detail=f"Unknown application IDs: {missing}")
        wrong_job = [aid for aid, a in found_map.items() if a.job_id != job_id]
        if wrong_job:
            raise HTTPException(
                status_code=400,
                detail=f"Applications do not belong to job {job_id}: {wrong_job}",
            )
        target_ids = list(dict.fromkeys(req.application_ids))
    else:
        apps = db.query(Application).filter(Application.job_id == job_id).all()
        target_ids = [a.id for a in apps]

    queued_ids: List[int] = []
    skipped_ids: List[int] = []
    for aid in target_ids:
        _, queued = queue_application_analysis(db, aid, force=req.force)
        if queued:
            queued_ids.append(aid)
        else:
            skipped_ids.append(aid)

    if queued_ids:
        background_tasks.add_task(run_batch_analysis, queued_ids)

    log_audit(
        db,
        action="batch_analysis_queued",
        actor=current_user,
        target_type="job",
        target_id=job_id,
        details={"queued_ids": queued_ids, "skipped_ids": skipped_ids},
    )
    db.commit()

    return {
        "job_id": job_id,
        "queued": len(queued_ids),
        "skipped_duplicates": len(skipped_ids),
        "queued_ids": queued_ids,
        "skipped_ids": skipped_ids,
        "total_targeted": len(target_ids),
    }


@router.post("/jobs/{job_id}/compare", response_model=dict)
def compare_candidates(
    job_id: int,
    req: CompareRequest,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Compare 2 to 3 applications for the same job with one row per requirement."""
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    apps = db.query(Application).filter(Application.id.in_(req.application_ids)).all()
    app_map = {a.id: a for a in apps}
    missing = [aid for aid in req.application_ids if aid not in app_map]
    if missing:
        raise HTTPException(status_code=404, detail=f"Unknown application IDs: {missing}")

    wrong_job = [aid for aid, a in app_map.items() if a.job_id != job_id]
    if wrong_job:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot compare mixed-job applications; IDs not in job {job_id}: {wrong_job}",
        )

    candidates = []
    req_order: List[str] = []
    per_cand_req_map: Dict[int, Dict[str, Dict[str, Any]]] = {}

    for aid in req.application_ids:
        app_obj = app_map[aid]
        user_obj = db.query(User).filter(User.id == app_obj.candidate_id).first()
        analysis = db.query(AnalysisResult).filter(AnalysisResult.application_id == aid).first()
        details = _safe_json_loads(analysis.details if analysis else None, {})
        flags = _safe_json_loads(analysis.flags if analysis else None, [])
        ev_list = details.get("requirement_evidence", [])
        skill_breakdown = details.get("skill_breakdown", {})

        cand_req_map: Dict[str, Dict[str, Any]] = {}
        for ev in ev_list:
            r_txt = ev.get("requirement", "")
            if r_txt not in req_order:
                req_order.append(r_txt)
            top = (ev.get("top_evidence") or [{}])[0]
            cand_req_map[r_txt] = {
                "score": ev.get("score"),
                "label": ev.get("label"),
                "closest_line": top.get("text", ""),
            }
        per_cand_req_map[aid] = cand_req_map

        candidates.append(
            {
                "application_id": app_obj.id,
                "candidate_email": user_obj.email if user_obj else None,
                "status": app_obj.status,
                "analysis_state": analysis.analysis_state if analysis else "unscheduled",
                "overall_score": analysis.overall_score if analysis else None,
                "semantic_score": analysis.semantic_score if analysis else None,
                "skill_coverage": analysis.skill_coverage if analysis else None,
                "must_have_coverage": analysis.must_have_coverage if analysis else None,
                "must_have_ratio": skill_breakdown.get("must_have_ratio"),
                "skill_breakdown": skill_breakdown,
                "flags": flags,
                "requirement_evidence": ev_list,
            }
        )

    requirement_rows = []
    for req_txt in req_order:
        cells = []
        for c in candidates:
            aid = c["application_id"]
            hit = per_cand_req_map[aid].get(req_txt, {"score": None, "label": "gap", "closest_line": ""})
            cells.append(
                {
                    "application_id": aid,
                    "candidate_email": c["candidate_email"],
                    **hit,
                }
            )
        requirement_rows.append({"requirement": req_txt, "results": cells})

    return {
        "job_id": job_id,
        "job_title": job.title,
        "decision_policy": HUMAN_DECISION_NOTICE,
        "candidates": candidates,
        "requirement_rows": requirement_rows,
    }


@router.delete("/applications/{application_id}", response_model=dict)
def admin_delete_application(
    application_id: int,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Admin-only deletion of an application and its uploaded resume files."""
    app_obj = db.query(Application).filter(Application.id == application_id).first()
    if not app_obj:
        raise HTTPException(status_code=404, detail="Application not found")

    files_to_delete = set()

    if app_obj.resume_path:
        files_to_delete.add(app_obj.resume_path)

    versions = db.query(ApplicationVersion).filter(
        ApplicationVersion.application_id == application_id
    ).all()

    for version in versions:
        if version.resume_path:
            files_to_delete.add(version.resume_path)

    try:
        db.delete(app_obj)

        log_audit(
            db,
            action="admin_deleted_application",
            actor=current_user,
            target_type="application",
            target_id=application_id,
        )

        db.commit()

    except Exception:
        db.rollback()
        raise

    # Remove physical files only after a successful commit.
    for path in files_to_delete:
        _safe_delete_resume_file(path)

    return {"msg": "Application deleted", "application_id": application_id}


@router.post("/retention/purge", response_model=dict)
def purge_expired_applications(
    days: Optional[int] = Query(default=None, ge=1, le=3650),
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Purge applications older than retention_days (default 180) and delete their files."""
    retention_days, purged_ids = purge_expired_applications_db(db, days=days, actor=current_user)
    return {"retention_days": retention_days, "purged_count": len(purged_ids), "purged_ids": purged_ids}


@router.get("/audit-logs", response_model=List[dict])
def list_audit_logs(
    limit: int = Query(default=100, ge=1, le=500),
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Return recent audit log entries (admin-only)."""
    logs = db.query(AuditLog).order_by(AuditLog.id.desc()).limit(limit).all()
    return [
        {
            "id": row.id,
            "actor_user_id": row.actor_user_id,
            "actor_role": row.actor_role,
            "action": row.action,
            "target_type": row.target_type,
            "target_id": row.target_id,
            "details": _safe_json_loads(row.details, row.details),
            "created_at": row.created_at,
        }
        for row in logs
    ]


@router.get("/settings", response_model=dict)
def get_admin_settings(
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Return current runtime settings (lexicon, weights, thresholds, model_tier, retention_days)."""
    return get_runtime_settings(db)


@router.put("/settings", response_model=dict)
def update_admin_settings(
    updates: SettingsUpdateRequest,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Update runtime settings (lexicon, weights, thresholds, model_tier, retention_days)."""
    payload = updates.model_dump(exclude_none=True)
    new_cfg = update_runtime_settings(db, payload)
    log_audit(
        db,
        action="settings_updated",
        actor=current_user,
        target_type="settings",
        details={"updated_keys": sorted(payload.keys())},
    )
    db.commit()
    return new_cfg
