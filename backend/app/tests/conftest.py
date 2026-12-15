import io
import os
import sys
import secrets
import tempfile
from pathlib import Path

# Ensure isolated test DB before importing app.
# SCORER_BACKEND is intentionally NOT overridden here — it is read from .env (or
# the environment) so tests run against whatever backend is configured (qwen, sbert,
# or fake).  To force a specific backend for a single run:
#   SCORER_BACKEND=fake pytest   (CI / no-GPU machines)
#   SCORER_BACKEND=qwen pytest   (GPU / full integration)
ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

# Create a unique database for every pytest process.
_TEST_DB_DIR = tempfile.TemporaryDirectory(
    prefix="talentlens_pytest_"
)

TEST_DB_PATH = os.path.join(
    _TEST_DB_DIR.name,
    "test_pytest.db"
)

# Configure isolated settings before importing the application.
os.environ["DATABASE_URL"] = (
    f"sqlite:///{Path(TEST_DB_PATH).as_posix()}"
)

os.environ["APP_ENV"] = "development"
os.environ["ADMIN_EMAIL"] = "test-admin@example.com"

# Test-only credentials compatible with Phase 4 security.
os.environ["ADMIN_PASSWORD"] = (
    secrets.token_urlsafe(32)
)

os.environ["SECRET_KEY"] = secrets.token_hex(32)
os.environ["COOKIE_SECURE"] = "false"
os.environ["CSRF_ENABLED"] = "true"

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.main import app
from backend.app.auth.utils import reset_rate_limits
from backend.app.db import database
from backend.app.models import Base
from scripts.create_admin import upsert_admin


class CsrfAsyncClient(AsyncClient):
    """AsyncClient that automatically mirrors the csrf_token cookie into X-CSRF-Token."""

    async def request(self, method, url, **kwargs):
        if method.upper() in ("POST", "PUT", "PATCH", "DELETE"):
            headers = dict(kwargs.pop("headers", {}) or {})
            if "X-CSRF-Token" not in headers and "x-csrf-token" not in headers:
                csrf = self.cookies.get("csrf_token")
                if csrf:
                    headers["X-CSRF-Token"] = csrf
            kwargs["headers"] = headers
        return await super().request(method, url, **kwargs)


@pytest.fixture
def make_pdf():
    """Factory fixture producing valid minimal single-page PDF bytes."""
    def _build(text: str = "Hi") -> bytes:
        safe = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        stream = f"BT /F1 12 Tf 72 720 Td ({safe}) Tj ET".encode("latin-1")
        objs = [
            b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
            b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n",
            b"4 0 obj\n<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream\nendobj\n",
            b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
        ]
        buf = io.BytesIO()
        buf.write(b"%PDF-1.4\n")
        offs = []
        for obj in objs:
            offs.append(buf.tell())
            buf.write(obj)
        xref = buf.tell()
        buf.write(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode())
        for off in offs:
            buf.write(f"{off:010d} 00000 n \n".encode())
        buf.write(f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
        return buf.getvalue()
    return _build


@pytest.fixture(scope="session", autouse=True)
def setup_db():

    # Never execute destructive operations against
    # an unexpected database.

    engine = database.engine

    if engine.url.get_backend_name() != "sqlite":
        raise RuntimeError(
            "Unsafe test database: expected isolated SQLite"
        )

    actual_path = Path(
        engine.url.database or ""
    ).resolve()

    expected_path = Path(TEST_DB_PATH).resolve()

    if actual_path != expected_path:
        raise RuntimeError(
            "Unsafe test database: database path mismatch"
        )

    try:
        Base.metadata.create_all(bind=engine)

        upsert_admin()

        yield

    finally:
        engine.dispose()
        _TEST_DB_DIR.cleanup()


@pytest.fixture(autouse=True)
def clear_rate_limits():
    reset_rate_limits()
    yield
    reset_rate_limits()


@pytest_asyncio.fixture
async def async_client():
    transport = ASGITransport(app=app)
    async with CsrfAsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client
