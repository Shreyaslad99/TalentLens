import asyncio
import logging
import os
import warnings
from contextlib import asynccontextmanager

# Suppress known-harmless deprecation noise from transformers / tokenizers
warnings.filterwarnings("ignore", message=".*torch_dtype.*deprecated.*", category=UserWarning)
warnings.filterwarnings("ignore", message=".*max_length.*ignored.*padding.*", category=UserWarning)

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.middleware.cors import CORSMiddleware

from backend.app.admin.router import router as admin_router
from backend.app.applications.router import router as applications_router
from backend.app.auth.router import router as auth_router
from backend.app.candidates.router import router as candidates_router
from backend.app.core.config import settings
from backend.app.db import SessionLocal
from backend.app.jobs.router import router as jobs_router
from backend.app.services.analysis import (
    purge_expired_applications_db,
    process_persistent_analysis_queue,
)

logger = logging.getLogger(__name__)


def _warm_model_cache() -> None:
    """Load the configured scoring model into memory at startup.

    This runs once in the server process so the first CV upload is instant.
    Errors are logged but never crash the server — scoring will fall back to
    lazy loading on first use.
    """
    backend = settings.SCORER_BACKEND.lower()
    if backend == "qwen":
        from backend.app.services.scoring import _get_qwen_models
        tier = settings.MODEL_TIER.lower()
        logger.info("Warming Qwen model cache (tier=%s) …", tier)
        _get_qwen_models(tier)
        logger.info("Qwen models ready.")
    elif backend == "sbert":
        from backend.app.services.scoring import _get_sbert_models
        logger.info("Warming SBERT model cache …")
        _get_sbert_models()
        logger.info("SBERT models ready.")
    # "fake" backend has nothing to load


async def _analysis_recovery_loop(
    stop_event: asyncio.Event,
) -> None:
    """Periodically process analysis work persisted in the database."""

    while not stop_event.is_set():

        try:
            await asyncio.to_thread(
                process_persistent_analysis_queue
            )

        except Exception as exc:
            logger.error(
                "Analysis recovery failed | error_type=%s",
                type(exc).__name__,
            )

        if stop_event.is_set():
            break

        try:
            await asyncio.wait_for(
                stop_event.wait(),
                timeout=30,
            )
        except asyncio.TimeoutError:
            pass


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Warm models, purge expired records and recover persistent analysis jobs."""
    # Warm the ML model before accepting any requests
    try:
        _warm_model_cache()
    except Exception as exc:
        logger.warning("Model warm-up failed (will retry on first request): %s", exc)

    db = SessionLocal()
    try:
        purge_expired_applications_db(db)
    except Exception:
        # Tables may not exist yet before Alembic migrations run on a brand-new DB
        db.rollback()
    finally:
        db.close()

    stop_event = asyncio.Event()

    recovery_task = asyncio.create_task(
        _analysis_recovery_loop(stop_event)
    )

    try:
        yield

    finally:
        stop_event.set()
        await recovery_task


app = FastAPI(title="TalentLens", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router, prefix="/api/auth", tags=["auth"])
app.include_router(jobs_router, prefix="/api/jobs", tags=["jobs"])
app.include_router(applications_router, prefix="/api/applications", tags=["applications"])
app.include_router(candidates_router, prefix="/api/candidates", tags=["candidates"])
app.include_router(admin_router, prefix="/api/admin", tags=["admin"])

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
FRONTEND_DIST_DIR = os.path.join(ROOT_DIR, "frontend", "dist")
FRONTEND_ASSETS_DIR = os.path.join(FRONTEND_DIST_DIR, "assets")
STATIC_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "static"))
os.makedirs(STATIC_DIR, exist_ok=True)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

if os.path.isdir(FRONTEND_ASSETS_DIR):
    app.mount("/assets", StaticFiles(directory=FRONTEND_ASSETS_DIR), name="assets")

FAVICON_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">'
    '<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
    '<stop offset="0%" stop-color="#38bdf8"/>'
    '<stop offset="100%" stop-color="#818cf8"/>'
    '</linearGradient></defs>'
    '<rect width="32" height="32" rx="8" fill="#0f172a"/>'
    '<circle cx="16" cy="16" r="8" fill="url(#g)"/>'
    '</svg>'
)


@app.get("/favicon.ico", include_in_schema=False)
def serve_favicon():
    return Response(content=FAVICON_SVG, media_type="image/svg+xml")


@app.get("/health", tags=["health"])
def health():
    return {"status": "ok"}


def _serve_spa_index():
    dist_index = os.path.join(FRONTEND_DIST_DIR, "index.html")
    if os.path.isfile(dist_index):
        return FileResponse(dist_index)
    legacy_index = os.path.join(STATIC_DIR, "index.html")
    if os.path.isfile(legacy_index):
        return FileResponse(legacy_index)
    return {"app": "TalentLens", "status": "ok"}


@app.get("/", include_in_schema=False)
def serve_index():
    return _serve_spa_index()


@app.get("/{full_path:path}", include_in_schema=False)
def serve_spa_fallback(full_path: str):
    if full_path == "api" or full_path.startswith("api/"):
        raise HTTPException(status_code=404, detail="Not Found")

    if os.path.isdir(FRONTEND_DIST_DIR):
        real_dist = os.path.realpath(FRONTEND_DIST_DIR)
        candidate = os.path.realpath(os.path.join(FRONTEND_DIST_DIR, full_path))
        try:
            inside = os.path.commonpath([real_dist, candidate]) == real_dist
        except ValueError:
            inside = False
        if inside and os.path.isfile(candidate):
            return FileResponse(candidate)

    return _serve_spa_index()
