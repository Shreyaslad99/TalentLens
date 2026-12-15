import json
import os
import uuid
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from backend.app.auth.utils import get_current_user, require_admin
from backend.app.db import get_db
from backend.app.models import (
    Application,
    ApplicationVersion,
    Job,
    StatusHistory,
    User,
    utcnow,
)
from backend.app.services.analysis import (
    UPLOAD_DIR,
    queue_resume_submission,
    _safe_delete_resume_file,
    run_application_analysis,
)
from backend.app.services.audit import log_audit
from backend.app.services.masking import mask_personal_data
from backend.app.services.parsing import parse_resume_upload

router = APIRouter()

os.makedirs(UPLOAD_DIR, exist_ok=True)

ALLOWED_APPLICATION_STATUSES = {
    "Received",
    "Under review",
    "Shortlisted",
    "Not selected",
    "Interview",
    "Offered",
    "Rejected",
    "Hired",
    "Withdrawn",
}


@router.post("/apply", response_model=dict)
async def apply_job(
    background_tasks: BackgroundTasks,
    job_id: int = Form(...),
    consent: bool = Form(...),
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Candidate applies (or re-applies) to an OPEN job with PDF/DOCX + consent."""
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job or job.status != "open":
        raise HTTPException(status_code=404, detail="Job not found or not open")

    parsed = parse_resume_upload(file, consent)
    _, masked_text = mask_personal_data(parsed.text, account_name=current_user.email)

    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in (".pdf", ".docx"):
        ext = f".{parsed.file_type}"
    random_name = f"{uuid.uuid4().hex}{ext}"
    file_path = os.path.join(UPLOAD_DIR, random_name)
    try:
        with open(file_path, "wb") as f:
            f.write(parsed.content)

        existing = (
            db.query(Application)
            .filter(Application.job_id == job_id, Application.candidate_id == current_user.id)
            .first()
        )

        if existing:
            old_status = existing.status
            existing.resume_path = file_path
            existing.original_filename = file.filename
            existing.resume_text = parsed.text
            existing.masked_text = masked_text
            existing.text_quality = parsed.text_quality
            existing.consent = consent
            existing.updated_at = utcnow()
            existing.status = "Received"

            db.add(
                ApplicationVersion(
                    application_id=existing.id,
                    resume_path=file_path,
                    original_filename=file.filename,
                    created_at=utcnow(),
                )
            )
            db.add(
                StatusHistory(
                    application_id=existing.id,
                    old_status=old_status,
                    new_status="Received",
                    changed_by_user_id=current_user.id,
                    changed_at=utcnow(),
                )
            )
            log_audit(
                db,
                action="application_reapplied",
                actor=current_user,
                target_type="application",
                target_id=existing.id,
            )
            db.flush()
            app_obj = existing
        else:
            app_obj = Application(
                job_id=job_id,
                candidate_id=current_user.id,
                status="Received",
                resume_path=file_path,
                original_filename=file.filename,
                resume_text=parsed.text,
                masked_text=masked_text,
                text_quality=parsed.text_quality,
                consent=consent,
                created_at=utcnow(),
            )
            db.add(app_obj)
            db.flush()

            db.add(
                ApplicationVersion(
                    application_id=app_obj.id,
                    resume_path=app_obj.resume_path,
                    original_filename=file.filename,
                    created_at=utcnow(),
                )
            )
            db.add(
                StatusHistory(
                    application_id=app_obj.id,
                    old_status="",
                    new_status="Received",
                    changed_by_user_id=current_user.id,
                    changed_at=utcnow(),
                )
            )
            log_audit(
                db,
                action="application_created",
                actor=current_user,
                target_type="application",
                target_id=app_obj.id,
            )
            db.flush()


        queue_resume_submission(
            db,
            app_obj.id,
            hidden_findings=parsed.hidden_text_findings,
        )

        application_id = app_obj.id
        application_status = app_obj.status

        db.commit()

    except Exception:
        db.rollback()
        _safe_delete_resume_file(file_path)
        raise

    background_tasks.add_task(
        run_application_analysis,
        application_id,
    )

    return {
        "application_id": application_id,
        "status": application_status,
    }


@router.get("/me", response_model=list)
async def my_applications(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return candidate's own applications showing only job_title, status, and last_change."""
    apps = (
        db.query(Application)
        .filter(Application.candidate_id == current_user.id)
        .order_by(Application.id.desc())
        .all()
    )
    result = []
    for a in apps:
        hist = (
            db.query(StatusHistory)
            .filter(StatusHistory.application_id == a.id)
            .order_by(StatusHistory.changed_at.desc(), StatusHistory.id.desc())
            .first()
        )
        result.append(
            {
                "job_title": a.job.title,
                "status": a.status,
                "last_change": hist.changed_at if hist else a.created_at,
            }
        )
    return result


@router.patch("/status/{application_id}", response_model=dict)
async def admin_change_status(
    application_id: int,
    new_status: Optional[str] = Form(default=None),
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Admin-only status update with status allow-list and history logging."""
    if not new_status or new_status not in ALLOWED_APPLICATION_STATUSES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid status. Allowed values: {sorted(ALLOWED_APPLICATION_STATUSES)}",
        )
    app_obj = db.query(Application).filter(Application.id == application_id).first()
    if not app_obj:
        raise HTTPException(status_code=404, detail="Application not found")

    old_status = app_obj.status
    app_obj.status = new_status
    app_obj.updated_at = utcnow()
    db.add(app_obj)
    db.add(
        StatusHistory(
            application_id=app_obj.id,
            old_status=old_status,
            new_status=new_status,
            changed_by_user_id=current_user.id,
            changed_at=utcnow(),
        )
    )
    log_audit(
        db,
        action="application_status_changed",
        actor=current_user,
        target_type="application",
        target_id=app_obj.id,
        details={"old_status": old_status, "new_status": new_status},
    )
    db.commit()
    return {"application_id": app_obj.id, "old_status": old_status, "status": app_obj.status}


@router.get("/versions/{application_id}", response_model=list)
async def get_application_versions(
    application_id: int,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Admin-only endpoint listing uploaded resume versions for an application."""
    app_obj = db.query(Application).filter(Application.id == application_id).first()
    if not app_obj:
        raise HTTPException(status_code=404, detail="Application not found")
    versions = (
        db.query(ApplicationVersion)
        .filter(ApplicationVersion.application_id == application_id)
        .order_by(ApplicationVersion.id.asc())
        .all()
    )
    return [
        {
            "id": v.id,
            "original_filename": v.original_filename,
            "resume_path": v.resume_path,
            "uploaded_at": v.created_at,
        }
        for v in versions
    ]
