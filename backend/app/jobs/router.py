from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from backend.app.auth.utils import require_admin
from backend.app.db import get_db
from backend.app.models import Job, JobSkill, User, utcnow
from backend.app.services.audit import log_audit
from backend.app.services.skills import suggest_skills_from_jd

router = APIRouter()

ALLOWED_STATUSES = {"draft", "open", "closed"}
ALLOWED_TRANSITIONS = {
    ("draft", "open"),
    ("open", "closed"),
    ("closed", "open"),
}


class JobSkillInput(BaseModel):
    skill_name: str = Field(min_length=1, max_length=100)
    must_have: bool = False

    @field_validator("skill_name")
    @classmethod
    def clean_skill_name(cls, v: str) -> str:
        cleaned = v.strip().lower()
        if not cleaned:
            raise ValueError("skill_name cannot be empty")
        return cleaned


def _validate_skills_list(skills: Optional[List[JobSkillInput]]) -> Optional[List[JobSkillInput]]:
    if skills is None:
        return None
    if len(skills) > 50:
        raise ValueError("At most 50 skills are allowed per job")
    seen = set()
    for item in skills:
        if item.skill_name in seen:
            raise ValueError(f"Duplicate skill '{item.skill_name}' is not allowed")
        seen.add(item.skill_name)
    return skills


class JobCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    location: str = Field(min_length=1, max_length=200)
    public_summary: str = Field(min_length=1)
    private_jd: str = Field(min_length=1)
    status: str = "draft"
    skills: List[JobSkillInput] = Field(default_factory=list)

    @field_validator("status")
    @classmethod
    def validate_status_value(cls, v: str) -> str:
        if v not in ALLOWED_STATUSES:
            raise ValueError(f"Invalid job status '{v}'")
        return v

    @field_validator("skills")
    @classmethod
    def validate_skills(cls, v: List[JobSkillInput]) -> List[JobSkillInput]:
        return _validate_skills_list(v) or []


class JobUpdateRequest(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    location: Optional[str] = Field(default=None, min_length=1, max_length=200)
    public_summary: Optional[str] = Field(default=None, min_length=1)
    private_jd: Optional[str] = Field(default=None, min_length=1)
    status: Optional[str] = None
    skills: Optional[List[JobSkillInput]] = None

    @field_validator("status")
    @classmethod
    def validate_status_value(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and v not in ALLOWED_STATUSES:
            raise ValueError(f"Invalid job status '{v}'")
        return v

    @field_validator("skills")
    @classmethod
    def validate_skills(cls, v: Optional[List[JobSkillInput]]) -> Optional[List[JobSkillInput]]:
        return _validate_skills_list(v)


class SuggestSkillsRequest(BaseModel):
    jd_text: str = Field(min_length=1)


def _sync_job_skills(db: Session, job: Job, skills: List[JobSkillInput]) -> None:
    db.query(JobSkill).filter(JobSkill.job_id == job.id).delete()
    for item in skills:
        db.add(JobSkill(job_id=job.id, skill_name=item.skill_name, must_have=item.must_have))


def _serialize_admin_job(db: Session, job: Job) -> dict:
    skill_rows = db.query(JobSkill).filter(JobSkill.job_id == job.id).all()
    skills = [{"id": s.id, "skill_name": s.skill_name, "must_have": bool(s.must_have)} for s in skill_rows]
    return {
        "id": job.id,
        "title": job.title,
        "location": job.location,
        "public_summary": job.public_summary,
        "private_jd": job.private_jd,
        "status": job.status,
        "owner_id": job.owner_id,
        "skills": skills,
        "created_at": job.created_at,
        "updated_at": job.updated_at,
    }


def _serialize_public_job(db: Session, job: Job) -> dict:
    """Return strictly public job fields + lowercase skill names (never must_have or private_jd)."""
    skill_rows = db.query(JobSkill).filter(JobSkill.job_id == job.id).all()
    return {
        "id": job.id,
        "title": job.title,
        "location": job.location,
        "public_summary": job.public_summary,
        "status": job.status,
        "skills": [s.skill_name for s in skill_rows],
    }


def _check_transition(old: str, new: str) -> None:
    if old == new:
        return
    if (old, new) not in ALLOWED_TRANSITIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid status transition from {old} to {new}",
        )


@router.post("/suggest-skills", response_model=dict)
def suggest_job_skills(
    req: SuggestSkillsRequest,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Admin-only helper to auto-suggest must-have/nice-to-have skills from JD text."""
    return {"suggestions": suggest_skills_from_jd(req.jd_text, db=db)}


@router.post("/", response_model=dict)
def create_job(
    job_in: JobCreateRequest,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Admin-only endpoint to create a job and persist validated job_skills."""
    new_job = Job(
        title=job_in.title,
        location=job_in.location,
        public_summary=job_in.public_summary,
        private_jd=job_in.private_jd,
        status=job_in.status,
        owner_id=current_user.id,
        created_at=utcnow(),
    )
    db.add(new_job)
    db.flush()
    _sync_job_skills(db, new_job, job_in.skills)
    log_audit(db, action="job_created", actor=current_user, target_type="job", target_id=new_job.id)
    db.commit()
    db.refresh(new_job)
    return _serialize_admin_job(db, new_job)


@router.get("/", response_model=List[dict])
def list_all_jobs_admin(
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Admin-only listing of all jobs (draft, open, closed)."""
    jobs = db.query(Job).order_by(Job.id.desc()).all()
    return [_serialize_admin_job(db, job) for job in jobs]


@router.get("/public", response_model=List[dict])
def list_public_jobs(db: Session = Depends(get_db)):
    """Public listing of OPEN jobs only (never includes private_jd, owner_id, or must_have)."""
    jobs = db.query(Job).filter(Job.status == "open").order_by(Job.id.desc()).all()
    return [_serialize_public_job(db, job) for job in jobs]


@router.get("/public/{job_id}", response_model=dict)
def get_public_job(job_id: int, db: Session = Depends(get_db)):
    """Public job detail: only OPEN jobs are visible; draft/closed return 404."""
    job = db.query(Job).filter(Job.id == job_id, Job.status == "open").first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return _serialize_public_job(db, job)


@router.get("/{job_id}", response_model=dict)
def get_job(
    job_id: int,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Admin-only full job detail (includes private_jd and job_skills)."""
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return _serialize_admin_job(db, job)


@router.put("/{job_id}", response_model=dict)
def edit_job(
    job_id: int,
    updates: JobUpdateRequest,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Admin-only endpoint to edit a job and validate status transitions."""
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    if updates.status is not None:
        _check_transition(job.status, updates.status)
        job.status = updates.status

    for field in ("title", "location", "public_summary", "private_jd"):
        val = getattr(updates, field)
        if val is not None:
            setattr(job, field, val)

    if updates.skills is not None:
        _sync_job_skills(db, job, updates.skills)

    job.updated_at = utcnow()
    db.add(job)
    log_audit(db, action="job_updated", actor=current_user, target_type="job", target_id=job.id)
    db.commit()
    db.refresh(job)
    return _serialize_admin_job(db, job)
