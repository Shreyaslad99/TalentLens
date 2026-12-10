import os
import sys
import uuid

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from backend.app.applications.router import UPLOAD_DIR
from backend.app.auth.utils import hash_password
from backend.app.core.config import settings
from backend.app.db import Base, SessionLocal, engine
from backend.app.models import (
    Application,
    ApplicationVersion,
    Job,
    JobSkill,
    StatusHistory,
    User,
    utcnow,
)
from backend.app.services.analysis import queue_application_analysis, run_application_analysis
from backend.app.services.masking import mask_personal_data
from scripts.create_admin import upsert_admin


def _write_dummy_pdf(text: str) -> tuple[str, bytes]:
    safe = text.replace("(", "[").replace(")", "]")
    content = (
        f"%PDF-1.4\n% Seeded TalentLens Resume\n% {safe[:200]}\n%%EOF\n"
    ).encode("utf-8")
    name = f"{uuid.uuid4().hex}.pdf"
    path = os.path.join(UPLOAD_DIR, name)
    with open(path, "wb") as f:
        f.write(content)
    return path, content


def seed() -> None:
    Base.metadata.create_all(bind=engine)
    upsert_admin()

    db = SessionLocal()
    try:
        admin = db.query(User).filter(User.email == settings.ADMIN_EMAIL).first()
        if db.query(Job).count() > 0:
            print("Database already contains jobs; skipping duplicate seeding.")
            return

        jobs_data = [
            {
                "title": "Backend Python Engineer",
                "location": "Bengaluru / Hybrid",
                "public_summary": "Build scalable REST APIs and data pipelines in Python and FastAPI.",
                "private_jd": (
                    "Build production REST APIs with FastAPI and SQLAlchemy.\n"
                    "Design relational database schemas in PostgreSQL.\n"
                    "Containerize services with Docker and automate CI/CD pipelines.\n"
                    "Write thorough automated tests with pytest."
                ),
                "status": "open",
                "skills": [
                    ("python", True),
                    ("fastapi", True),
                    ("postgres", True),
                    ("docker", False),
                    ("ci/cd", False),
                ],
            },
            {
                "title": "Full-Stack TypeScript Engineer",
                "location": "Remote (India)",
                "public_summary": "Develop modern web interfaces with React and Node.js services.",
                "private_jd": (
                    "Build responsive UI components with React and TypeScript.\n"
                    "Implement backend APIs in Node.js and PostgreSQL.\n"
                    "Deploy workloads to AWS and Kubernetes."
                ),
                "status": "open",
                "skills": [
                    ("typescript", True),
                    ("react", True),
                    ("node.js", True),
                    ("aws", False),
                    ("kubernetes", False),
                ],
            },
            {
                "title": "ML Platform Engineer (Upcoming)",
                "location": "Pune",
                "public_summary": "Internal draft role for local model serving.",
                "private_jd": "Confidential internal ML platform roadmap and PyTorch serving requirements.",
                "status": "draft",
                "skills": [("python", True), ("pytorch", True)],
            },
        ]

        created_jobs = []
        for jd in jobs_data:
            job = Job(
                title=jd["title"],
                location=jd["location"],
                public_summary=jd["public_summary"],
                private_jd=jd["private_jd"],
                status=jd["status"],
                owner_id=admin.id,
                created_at=utcnow(),
            )
            db.add(job)
            db.flush()
            for skill_name, must_have in jd["skills"]:
                db.add(JobSkill(job_id=job.id, skill_name=skill_name, must_have=must_have))
            created_jobs.append(job)

        candidates_data = [
            (
                "alice@example.com",
                "Alice Sharma",
                (
                    "Name: Alice Sharma\nEmail: alice@example.com\nPhone: +91-9876543210\n"
                    "Experience\n"
                    "Built production REST APIs using Python, FastAPI, and SQLAlchemy.\n"
                    "Managed PostgreSQL schemas and migrations for high-traffic services.\n"
                    "Containerized apps with Docker and maintained GitHub CI/CD pipelines.\n"
                    "Skills\nPython, FastAPI, Postgres, Docker, CI/CD, Git"
                ),
            ),
            (
                "bob@example.com",
                "Bob Verma",
                (
                    "Name: Bob Verma\nEmail: bob@example.com\nPhone: +91-9123456789\n"
                    "Experience\n"
                    "Developed backend scripts in Python and automated Linux tasks.\n"
                    "Built React dashboards with JavaScript and Node.js.\n"
                    "Skills\nPython, JavaScript, Node.js, React, Linux"
                ),
            ),
            (
                "charlie@example.com",
                "Charlie Nair",
                (
                    "Name: Charlie Nair\nEmail: charlie@example.com\n"
                    "Experience\n"
                    "Worked on Java Spring Boot microservices and MySQL databases.\n"
                    "Skills\nJava, SQL, Git"
                ),
            ),
        ]

        open_job = created_jobs[0]
        app_ids = []
        for email, full_name, resume_text in candidates_data:
            user = User(
                email=email,
                password_hash=hash_password("CandPass123!"),
                role="candidate",
                consent=True,
                created_at=utcnow(),
            )
            db.add(user)
            db.flush()

            path, _ = _write_dummy_pdf(resume_text)
            _, masked = mask_personal_data(resume_text, resume_name=full_name, account_name=email)
            app_obj = Application(
                job_id=open_job.id,
                candidate_id=user.id,
                status="Received",
                resume_path=path,
                original_filename=f"{full_name.lower().replace(' ', '_')}.pdf",
                resume_text=resume_text,
                masked_text=masked,
                text_quality="ok",
                consent=True,
                created_at=utcnow(),
            )
            db.add(app_obj)
            db.flush()
            db.add(
                ApplicationVersion(
                    application_id=app_obj.id,
                    resume_path=path,
                    original_filename=app_obj.original_filename,
                    created_at=utcnow(),
                )
            )
            db.add(
                StatusHistory(
                    application_id=app_obj.id,
                    old_status="",
                    new_status="Received",
                    changed_by_user_id=user.id,
                    changed_at=utcnow(),
                )
            )
            app_ids.append(app_obj.id)

        db.commit()

        for aid in app_ids:
            queue_application_analysis(db, aid, force=True)
            run_application_analysis(aid, db=db)

        print(f"Seeded {len(created_jobs)} jobs and {len(app_ids)} analyzed applications.")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
