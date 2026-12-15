import json
from threading import BoundedSemaphore
from starlette.concurrency import run_in_threadpool
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status
from sqlalchemy.orm import Session

from backend.app.auth.utils import get_current_user
from backend.app.core.config import settings
from backend.app.db import get_db
from backend.app.models import Application, ApplicationVersion, SelfCheckLog, User, utcnow
from backend.app.services.analysis import _safe_delete_resume_file
from backend.app.services.antigaming import detect_anti_gaming_flags
from backend.app.services.audit import log_audit
from backend.app.services.masking import mask_personal_data
from backend.app.services.parsing import parse_resume_upload
from backend.app.services.scoring import score_candidate
from backend.app.services.settings_service import get_runtime_settings
from backend.app.services.skills import suggest_skills_from_jd

router = APIRouter()

# Per-process resource protection.
MAX_CONCURRENT_SELF_CHECKS = 2
MAX_JD_CHARS = 30000
MAX_RESUME_CHARS = 100000
MAX_SKILLS_JSON_CHARS = 20000

_self_check_slots = BoundedSemaphore(
    MAX_CONCURRENT_SELF_CHECKS
)


def _run_self_check_scoring(**kwargs):
    # Release the slot only after inference actually finishes.
    try:
        return score_candidate(**kwargs)
    finally:
        _self_check_slots.release()



def _build_improvement_tips(scoring: dict, flags: List[dict]) -> List[str]:
    tips: List[str] = []
    sb = scoring.get("skill_breakdown", {})
    missing_mh = sb.get("missing_must_have") or []
    missing_nh = sb.get("missing_nice_to_have") or []

    if missing_mh:
        tips.append(
            "Highlight hands-on experience with required skills if you have it: " + ", ".join(missing_mh)
        )
    if missing_nh:
        tips.append(
            "Consider mentioning relevant nice-to-have skills if applicable: " + ", ".join(missing_nh[:5])
        )

    weak_reqs = [
        ev["requirement"]
        for ev in scoring.get("requirement_evidence", [])
        if ev.get("label") in ("gap", "partial")
    ]
    if weak_reqs:
        tips.append(
            f"Add concrete project impact/metrics addressing: {weak_reqs[0]}"
        )

    for fl in flags:
        code = fl.get("code")
        if code == "very_low_text_extraction":
            tips.append("Your uploaded file yielded very little text; use a text-based PDF/DOCX instead of a scanned image.")
        elif code == "skill_stuffing":
            tips.append("Demonstrate listed skills inside Experience/Project bullet points rather than repeating them in a list.")
        elif code == "jd_pasted_into_resume":
            tips.append("Rewrite bullets in your own words with real project outcomes instead of copying JD sentences.")
        elif code == "hidden_or_white_text":
            tips.append("Remove hidden, white-colored, or microscopic formatting from your document.")

    if not tips:
        tips.append("Strong alignment! Tailor bullet points with measurable outcomes for each requirement.")
    return tips


@router.get("/me", response_model=dict)
async def get_my_profile(current_user: User = Depends(get_current_user)):
    """Return the authenticated candidate's own profile summary."""
    return {
        "id": current_user.id,
        "email": current_user.email,
        "role": current_user.role,
        "consent": current_user.consent,
        "created_at": current_user.created_at,
    }


@router.post("/self-check", response_model=dict)
async def self_check_resume(
    jd_text: str = Form(...),
    consent: bool = Form(...),
    skills_json: Optional[str] = Form(default=None),
    resume_text: Optional[str] = Form(default=None),
    file: Optional[UploadFile] = File(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Candidate self-check (upload or pasted text) against their own JD; never touches company JDs."""
    if len(jd_text) > MAX_JD_CHARS:
        raise HTTPException(
            status_code=413,
            detail="Job description exceeds 30,000 characters",
        )

    if resume_text and len(resume_text) > MAX_RESUME_CHARS:
        raise HTTPException(
            status_code=413,
            detail="Resume text exceeds 100,000 characters",
        )

    if skills_json and len(skills_json) > MAX_SKILLS_JSON_CHARS:
        raise HTTPException(
            status_code=413,
            detail="Skills data exceeds 20,000 characters",
        )

    if not jd_text.strip():
        raise HTTPException(status_code=400, detail="Job description text is required")
    if not consent:
        raise HTTPException(status_code=400, detail="Consent is required")
    if file is None and not (resume_text and resume_text.strip()):
        raise HTTPException(status_code=400, detail="Provide either a resume file or pasted resume_text")

    # Hourly rate limit is disabled — candidates may run unlimited self-checks.

    hidden_findings: List[str] = []
    if file is not None:
        parsed = parse_resume_upload(file, consent)
        raw_text = parsed.text
        hidden_findings = parsed.hidden_text_findings
    else:
        raw_text = (resume_text or "").strip()

    if len(raw_text) > MAX_RESUME_CHARS:
        raise HTTPException(
            status_code=413,
            detail="Extracted resume exceeds 100,000 characters",
        )

    _, masked_text = mask_personal_data(
        raw_text,
        account_name=current_user.email,
    )

    job_skills: List[dict] = []
    if skills_json:
        try:
            loaded = json.loads(skills_json)
            if isinstance(loaded, list):
                for item in loaded:
                    if isinstance(item, str) and item.strip():
                        job_skills.append({"skill_name": item.strip().lower(), "must_have": True})
                    elif isinstance(item, dict) and item.get("skill_name"):
                        job_skills.append(
                            {"skill_name": str(item["skill_name"]).strip().lower(), "must_have": bool(item.get("must_have", False))}
                        )
        except Exception:
            raise HTTPException(status_code=400, detail="Invalid skills_json format")
    else:
        job_skills = suggest_skills_from_jd(jd_text, db=db)

    runtime_cfg = get_runtime_settings(db)
    if not _self_check_slots.acquire(blocking=False):
        raise HTTPException(
            status_code=429,
            detail="Resume analysis is busy. Please try again shortly.",
            headers={"Retry-After": "5"},
        )

    result = await run_in_threadpool(
        _run_self_check_scoring,
        masked_resume=masked_text,
        jd_text=jd_text,
        job_skills=job_skills,
        runtime_cfg=runtime_cfg,
    )
    flags = detect_anti_gaming_flags(
        resume_text=raw_text or masked_text,
        jd_text=jd_text,
        hidden_text_findings=hidden_findings,
        lexicon=runtime_cfg.get("skill_lexicon"),
    )
    tips = _build_improvement_tips(result, flags)

    db.add(SelfCheckLog(user_id=current_user.id, created_at=utcnow()))
    log_audit(db, action="candidate_self_check", actor=current_user, target_type="self_check")
    db.commit()

    return {
        "overall_score": result["overall_score"],
        "semantic_score": result["semantic_score"],
        "skill_coverage": result["skill_coverage"],
        "must_have_coverage": result["must_have_coverage"],
        "must_have_ratio": result["must_have_ratio"],
        "skill_breakdown": result["skill_breakdown"],
        "requirement_evidence": result["requirement_evidence"],
        "improvement_tips": tips,
        "masked_preview": masked_text[:2000],
        "remaining_checks_this_hour": None,  # no limit enforced
    }


@router.delete("/me/data", response_model=dict)
async def delete_my_data(
    response: Response,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Allow a candidate to delete all their applications, uploaded files, and account data."""
    if current_user.role == "admin":
        raise HTTPException(status_code=400, detail="Admin accounts cannot be deleted via self-service")

    apps = db.query(Application).filter(Application.candidate_id == current_user.id).all()
    deleted_apps = len(apps)
    files_to_delete = set()

    for app_obj in apps:
        if app_obj.resume_path:
            files_to_delete.add(app_obj.resume_path)

        versions = db.query(ApplicationVersion).filter(
            ApplicationVersion.application_id == app_obj.id
        ).all()

        for version in versions:
            if version.resume_path:
                files_to_delete.add(version.resume_path)

    user_id = current_user.id

    try:
        db.query(SelfCheckLog).filter(
            SelfCheckLog.user_id == user_id
        ).delete()

        db.delete(current_user)

        log_audit(
            db,
            action="candidate_deleted_own_data",
            actor=None,
            target_type="user",
            target_id=user_id,
            details={"deleted_applications": deleted_apps},
        )

        db.commit()

    except Exception:
        db.rollback()
        raise

    # Remove physical files only after a successful commit.
    for path in files_to_delete:
        _safe_delete_resume_file(path)

    response.delete_cookie(key="access_token")
    response.delete_cookie(key="csrf_token")
    return {"msg": "Your data and account have been deleted", "deleted_applications": deleted_apps}
