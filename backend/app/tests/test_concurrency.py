from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

from backend.app.db import SessionLocal
from backend.app.models import (
    User,
    Job,
    Application,
    AnalysisResult,
)
from backend.app.services.analysis import (
    queue_application_analysis,
)


def test_concurrent_queue_requests():

    db = SessionLocal()

    try:
        admin = db.query(User).filter(
            User.role == "admin"
        ).first()

        candidate = User(
            email=f"concurrent_{uuid4().hex}@example.com",
            password_hash="x",
            role="candidate",
            consent=True,
        )

        db.add(candidate)
        db.flush()

        job = Job(
            title="Concurrency Test Job",
            location="Remote",
            public_summary="Test",
            private_jd="Build Python APIs.",
            status="open",
            owner_id=admin.id,
        )

        db.add(job)
        db.flush()

        application = Application(
            job_id=job.id,
            candidate_id=candidate.id,
            status="Received",
            resume_text="Built Python APIs",
            masked_text="Built Python APIs",
            text_quality="low",
            consent=True,
        )

        db.add(application)
        db.commit()

        application_id = application.id

    finally:
        db.close()

    workers = 8
    barrier = Barrier(workers)

    def queue_worker():
        session = SessionLocal()

        try:
            barrier.wait(timeout=15)

            record, queued = queue_application_analysis(
                session,
                application_id,
            )

            return record.id, queued

        finally:
            session.close()

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [
            pool.submit(queue_worker)
            for _ in range(workers)
        ]

        results = [
            future.result(timeout=30)
            for future in futures
        ]

    successful = sum(
        int(queued)
        for _, queued in results
    )

    unique_ids = {
        record_id
        for record_id, _ in results
    }

    db = SessionLocal()

    try:
        count = db.query(AnalysisResult).filter(
            AnalysisResult.application_id == application_id
        ).count()

        print(f"\nConcurrent requests: {workers}")
        print(f"Successful queue requests: {successful}")
        print(f"Rejected duplicate requests: {workers - successful}")
        print(f"Unique analysis IDs: {len(unique_ids)}")
        print(f"Database analysis records: {count}")

        assert successful == 1
        assert len(unique_ids) == 1
        assert count == 1

    finally:
        db.close()


def test_concurrent_worker_execution(monkeypatch):

    import time
    from threading import Lock
    import backend.app.services.analysis as analysis_mod

    db = SessionLocal()

    try:
        admin = db.query(User).filter(
            User.role == "admin"
        ).first()

        candidate = User(
            email=f"worker_{uuid4().hex}@example.com",
            password_hash="x",
            role="candidate",
            consent=True,
        )

        db.add(candidate)
        db.flush()

        job = Job(
            title="Worker Concurrency Test",
            location="Remote",
            public_summary="Test",
            private_jd="Build Python APIs.",
            status="open",
            owner_id=admin.id,
        )

        db.add(job)
        db.flush()

        application = Application(
            job_id=job.id,
            candidate_id=candidate.id,
            status="Received",
            resume_text="Built Python APIs",
            masked_text="Built Python APIs",
            text_quality="low",
            consent=True,
        )

        db.add(application)
        db.commit()

        application_id = application.id

        _, queued = queue_application_analysis(
            db,
            application_id,
        )

        assert queued is True

    finally:
        db.close()

    calls = []
    lock = Lock()

    def mock_scorer(*args, **kwargs):

        with lock:
            calls.append(1)

        time.sleep(1)

        raise RuntimeError(
            "Controlled concurrency test failure"
        )

    monkeypatch.setattr(
        analysis_mod,
        "score_candidate",
        mock_scorer,
    )

    workers = 8
    barrier = Barrier(workers)

    def run_worker():

        barrier.wait(timeout=15)

        analysis_mod.run_application_analysis(
            application_id
        )

    with ThreadPoolExecutor(max_workers=workers) as pool:

        futures = [
            pool.submit(run_worker)
            for _ in range(workers)
        ]

        for future in futures:
            future.result(timeout=60)

    db = SessionLocal()

    try:
        record = db.query(AnalysisResult).filter(
            AnalysisResult.application_id == application_id
        ).one()

        print(f"\nConcurrent workers: {workers}")
        print(f"Actual scorer executions: {len(calls)}")
        print(f"Prevented executions: {workers - len(calls)}")
        print(f"Final analysis state: {record.analysis_state}")

        assert len(calls) == 1
        assert record.analysis_state == "failed"

    finally:
        db.close()


def test_concurrent_requeue_requests():

    db = SessionLocal()

    try:
        admin = db.query(User).filter(
            User.role == "admin"
        ).first()

        candidate = User(
            email=f"concurrent_{uuid4().hex}@example.com",
            password_hash="x",
            role="candidate",
            consent=True,
        )

        db.add(candidate)
        db.flush()

        job = Job(
            title="Concurrency Test Job",
            location="Remote",
            public_summary="Test",
            private_jd="Build Python APIs.",
            status="open",
            owner_id=admin.id,
        )

        db.add(job)
        db.flush()

        application = Application(
            job_id=job.id,
            candidate_id=candidate.id,
            status="Received",
            resume_text="Built Python APIs",
            masked_text="Built Python APIs",
            text_quality="low",
            consent=True,
        )

        db.add(application)
        db.commit()

        application_id = application.id

        from datetime import timedelta
        from backend.app.services.analysis import utcnow
        from backend.app.core.config import settings

        record, queued = queue_application_analysis(
            db, application_id
        )

        assert queued is True

        record.queued_at = utcnow() - timedelta(
            minutes=settings.STUCK_PENDING_MINUTES + 5
        )

        db.commit()

    finally:
        db.close()

    workers = 8
    barrier = Barrier(workers)

    def queue_worker():
        session = SessionLocal()

        try:
            barrier.wait(timeout=15)

            record, queued = queue_application_analysis(
                session,
                application_id,
            )

            return record.id, queued

        finally:
            session.close()

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [
            pool.submit(queue_worker)
            for _ in range(workers)
        ]

        results = [
            future.result(timeout=30)
            for future in futures
        ]

    successful = sum(
        int(queued)
        for _, queued in results
    )

    unique_ids = {
        record_id
        for record_id, _ in results
    }

    db = SessionLocal()

    try:
        count = db.query(AnalysisResult).filter(
            AnalysisResult.application_id == application_id
        ).count()

        print(f"\nConcurrent requests: {workers}")
        print(f"Successful queue requests: {successful}")
        print(f"Rejected duplicate requests: {workers - successful}")
        print(f"Unique analysis IDs: {len(unique_ids)}")
        print(f"Database analysis records: {count}")

        assert successful == 1
        assert len(unique_ids) == 1
        assert count == 1

    finally:
        db.close()


def test_stale_worker_failure_cannot_overwrite(monkeypatch):

    from datetime import timedelta
    import backend.app.services.analysis as analysis_mod
    from backend.app.core.config import settings

    db = SessionLocal()

    try:
        admin = db.query(User).filter(
            User.role == "admin"
        ).first()

        candidate = User(
            email=f"stale_{uuid4().hex}@example.com",
            password_hash="x",
            role="candidate",
            consent=True,
        )

        db.add(candidate)
        db.flush()

        job = Job(
            title="Stale Worker Test",
            location="Remote",
            public_summary="Test",
            private_jd="Build Python APIs.",
            status="open",
            owner_id=admin.id,
        )

        db.add(job)
        db.flush()

        application = Application(
            job_id=job.id,
            candidate_id=candidate.id,
            status="Received",
            resume_text="Built Python APIs",
            masked_text="Built Python APIs",
            text_quality="low",
            consent=True,
        )

        db.add(application)
        db.commit()

        application_id = application.id

        _, queued = queue_application_analysis(
            db, application_id
        )

        assert queued is True

    finally:
        db.close()

    calls = []

    def stale_scorer(*args, **kwargs):

        calls.append(1)

        session = kwargs["db"]

        record = session.query(AnalysisResult).filter(
            AnalysisResult.application_id == application_id
        ).one()

        assert record.analysis_state == "running"

        record.started_at = (
            analysis_mod.utcnow()
            - timedelta(
                minutes=settings.STUCK_PENDING_MINUTES + 5
            )
        )

        session.commit()

        assert analysis_mod.reset_stuck_analyses(
            session
        ) >= 1

        session.refresh(record)

        assert record.analysis_state == "failed"

        replacement, queued = queue_application_analysis(
            session, application_id
        )

        assert queued is True
        assert replacement.analysis_state == "pending"

        raise RuntimeError("Expired worker failure")

    monkeypatch.setattr(
        analysis_mod,
        "score_candidate",
        stale_scorer,
    )

    analysis_mod.run_application_analysis(application_id)

    db = SessionLocal()

    try:
        record = db.query(AnalysisResult).filter(
            AnalysisResult.application_id == application_id
        ).one()

        print(f"\nExpired worker executions: {len(calls)}")
        print(f"Replacement analysis state: {record.analysis_state}")
        print(f"Replacement error: {record.error}")

        assert len(calls) == 1
        assert record.analysis_state == "pending"
        assert record.error is None
        assert record.started_at is None

    finally:
        db.close()


def test_stale_worker_success_cannot_overwrite(monkeypatch):

    from datetime import timedelta
    import backend.app.services.analysis as analysis_mod
    from backend.app.core.config import settings

    db = SessionLocal()

    try:
        admin = db.query(User).filter(
            User.role == "admin"
        ).first()

        candidate = User(
            email=f"stale_{uuid4().hex}@example.com",
            password_hash="x",
            role="candidate",
            consent=True,
        )

        db.add(candidate)
        db.flush()

        job = Job(
            title="Stale Worker Test",
            location="Remote",
            public_summary="Test",
            private_jd="Build Python APIs.",
            status="open",
            owner_id=admin.id,
        )

        db.add(job)
        db.flush()

        application = Application(
            job_id=job.id,
            candidate_id=candidate.id,
            status="Received",
            resume_text="Built Python APIs",
            masked_text="Built Python APIs",
            text_quality="low",
            consent=True,
        )

        db.add(application)
        db.commit()

        application_id = application.id

        _, queued = queue_application_analysis(
            db, application_id
        )

        assert queued is True

    finally:
        db.close()

    original_scorer = analysis_mod.score_candidate

    calls = []

    def stale_scorer(*args, **kwargs):

        calls.append(1)

        session = kwargs["db"]

        record = session.query(AnalysisResult).filter(
            AnalysisResult.application_id == application_id
        ).one()

        assert record.analysis_state == "running"

        record.started_at = (
            analysis_mod.utcnow()
            - timedelta(
                minutes=settings.STUCK_PENDING_MINUTES + 5
            )
        )

        session.commit()

        assert analysis_mod.reset_stuck_analyses(
            session
        ) >= 1

        session.refresh(record)

        assert record.analysis_state == "failed"

        replacement, queued = queue_application_analysis(
            session, application_id
        )

        assert queued is True
        assert replacement.analysis_state == "pending"

        cfg = dict(kwargs.get("runtime_cfg") or {})
        cfg["scorer_backend"] = "fake"
        cfg["model_tier"] = "light"
        kwargs["runtime_cfg"] = cfg

        result = original_scorer(*args, **kwargs)

        calls.append("scoring_completed")

        return result

    monkeypatch.setattr(
        analysis_mod,
        "score_candidate",
        stale_scorer,
    )

    analysis_mod.run_application_analysis(application_id)

    db = SessionLocal()

    try:
        record = db.query(AnalysisResult).filter(
            AnalysisResult.application_id == application_id
        ).one()

        print(f"\nExpired worker scoring completed: {calls}")
        print(f"Replacement analysis state: {record.analysis_state}")
        print(f"Replacement error: {record.error}")

        assert calls == [1, "scoring_completed"]
        assert record.analysis_state == "pending"
        assert record.error is None
        assert record.started_at is None

    finally:
        db.close()
