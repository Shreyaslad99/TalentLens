from datetime import datetime, timezone
from enum import Enum
import sqlalchemy as sa
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship
from backend.app.db import Base


def utcnow() -> datetime:
    """Return current UTC timestamp (timezone-aware)."""
    return datetime.now(timezone.utc)


class RoleEnum(str, Enum):
    admin = "admin"
    candidate = "candidate"


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    password_hash = Column(String, nullable=False)
    role = Column(String, nullable=False, default=RoleEnum.candidate.value)
    consent = Column(Boolean, default=False, nullable=False)
    created_at = Column(
        DateTime(timezone=True),
        default=utcnow,
        server_default=sa.text("CURRENT_TIMESTAMP"),
        nullable=False,
    )

    jobs = relationship("Job", back_populates="owner")
    applications = relationship("Application", back_populates="candidate", cascade="all, delete-orphan")


class Job(Base):
    __tablename__ = "jobs"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, nullable=False)
    location = Column(String, nullable=False)
    public_summary = Column(String, nullable=False)
    private_jd = Column(Text, nullable=False)
    status = Column(String, nullable=False, default="draft")
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(
        DateTime(timezone=True),
        default=utcnow,
        server_default=sa.text("CURRENT_TIMESTAMP"),
        nullable=False,
    )
    updated_at = Column(DateTime(timezone=True), nullable=True)

    owner = relationship("User", back_populates="jobs")
    applications = relationship("Application", back_populates="job", cascade="all, delete-orphan")
    skill_items = relationship("JobSkill", back_populates="job", cascade="all, delete-orphan")
    requirement_cache = relationship(
        "JobRequirementCache", back_populates="job", uselist=False, cascade="all, delete-orphan"
    )


class JobSkill(Base):
    __tablename__ = "job_skills"

    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(Integer, ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False)
    skill_name = Column(String, nullable=False)
    must_have = Column(Boolean, server_default=sa.false(), default=False, nullable=False)

    job = relationship("Job", back_populates="skill_items")


class JobRequirementCache(Base):
    __tablename__ = "job_requirement_caches"
    __table_args__ = (UniqueConstraint("job_id", name="uq_job_requirement_cache_job"),)

    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(Integer, ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False)
    jd_hash = Column(String, nullable=False)
    model_name = Column(String, nullable=False)
    requirements_json = Column(Text, nullable=False)
    embeddings_json = Column(Text, nullable=False)
    updated_at = Column(
        DateTime(timezone=True),
        default=utcnow,
        server_default=sa.text("CURRENT_TIMESTAMP"),
        nullable=False,
    )

    job = relationship("Job", back_populates="requirement_cache")


class Application(Base):
    __tablename__ = "applications"
    __table_args__ = (UniqueConstraint("job_id", "candidate_id", name="uq_application_job_candidate"),)

    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(Integer, ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False)
    candidate_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    status = Column(String, default="Received", nullable=False)
    resume_path = Column(String, nullable=True)
    original_filename = Column(String, nullable=True)
    resume_text = Column(Text, nullable=True)
    masked_text = Column(Text, nullable=True)
    text_quality = Column(String, server_default="low", default="low", nullable=False)
    consent = Column(Boolean, server_default=sa.false(), default=False, nullable=False)
    created_at = Column(
        DateTime(timezone=True),
        default=utcnow,
        server_default=sa.text("CURRENT_TIMESTAMP"),
        nullable=False,
    )
    updated_at = Column(DateTime(timezone=True), nullable=True)

    job = relationship("Job", back_populates="applications")
    candidate = relationship("User", back_populates="applications")
    versions = relationship("ApplicationVersion", back_populates="application", cascade="all, delete-orphan")
    status_histories = relationship("StatusHistory", back_populates="application", cascade="all, delete-orphan")
    analysis = relationship("AnalysisResult", back_populates="application", uselist=False, cascade="all, delete-orphan")


class ApplicationVersion(Base):
    __tablename__ = "application_versions"

    id = Column(Integer, primary_key=True, index=True)
    application_id = Column(Integer, ForeignKey("applications.id", ondelete="CASCADE"), nullable=False)
    resume_path = Column(String, nullable=False)
    original_filename = Column(String, nullable=True)
    created_at = Column(
        DateTime(timezone=True),
        default=utcnow,
        server_default=sa.text("CURRENT_TIMESTAMP"),
        nullable=False,
    )

    application = relationship("Application", back_populates="versions")


class StatusHistory(Base):
    __tablename__ = "status_histories"

    id = Column(Integer, primary_key=True, index=True)
    application_id = Column(Integer, ForeignKey("applications.id", ondelete="CASCADE"), nullable=False)
    old_status = Column(String, nullable=False)
    new_status = Column(String, nullable=False)
    changed_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    changed_at = Column(
        DateTime(timezone=True),
        default=utcnow,
        server_default=sa.text("CURRENT_TIMESTAMP"),
        nullable=False,
    )

    application = relationship("Application", back_populates="status_histories")


class AnalysisResult(Base):
    __tablename__ = "analysis_results"
    __table_args__ = (UniqueConstraint("application_id", name="uq_analysis_application"),)

    id = Column(Integer, primary_key=True, index=True)
    application_id = Column(Integer, ForeignKey("applications.id", ondelete="CASCADE"), nullable=False)
    analysis_state = Column(String, server_default="pending", default="pending", nullable=False)
    error = Column(Text, nullable=True)
    overall_score = Column(Float, nullable=True)
    semantic_score = Column(Float, nullable=True)
    skill_coverage = Column(Float, nullable=True)
    must_have_coverage = Column(Float, nullable=True)
    flags = Column(Text, nullable=True)
    details = Column(Text, nullable=True)
    model_names = Column(Text, nullable=True)
    queued_at = Column(DateTime(timezone=True), default=utcnow, nullable=True)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)

    application = relationship("Application", back_populates="analysis")


class SelfCheckLog(Base):
    __tablename__ = "self_check_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    created_at = Column(
        DateTime(timezone=True),
        default=utcnow,
        server_default=sa.text("CURRENT_TIMESTAMP"),
        nullable=False,
    )


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    actor_user_id = Column(Integer, nullable=True)
    actor_role = Column(String, nullable=True)
    action = Column(String, nullable=False)
    target_type = Column(String, nullable=True)
    target_id = Column(String, nullable=True)
    details = Column(Text, nullable=True)
    created_at = Column(
        DateTime(timezone=True),
        default=utcnow,
        server_default=sa.text("CURRENT_TIMESTAMP"),
        nullable=False,
    )


class AppSetting(Base):
    __tablename__ = "app_settings"

    key = Column(String, primary_key=True)
    value = Column(Text, nullable=False)
    updated_at = Column(
        DateTime(timezone=True),
        default=utcnow,
        server_default=sa.text("CURRENT_TIMESTAMP"),
        nullable=False,
    )
