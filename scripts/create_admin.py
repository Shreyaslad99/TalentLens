import os
import sys

# Allow running directly as `python scripts/create_admin.py`
ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from sqlalchemy.orm import Session

from backend.app.auth.utils import hash_password
from backend.app.core.config import settings
from backend.app.db import SessionLocal
from backend.app.models import User


def upsert_admin() -> None:
    """Create or update the single admin account from ADMIN_EMAIL / ADMIN_PASSWORD."""
    admin_email = settings.ADMIN_EMAIL
    admin_password = settings.ADMIN_PASSWORD

    if not admin_email.strip():
        raise RuntimeError("ADMIN_EMAIL cannot be empty")

    if not 12 <= len(admin_password) <= 1024:
        raise RuntimeError(
            "Set ADMIN_PASSWORD to a strong password of at least 12 characters."
        )

    if admin_password.lower() in {
        "administrator",
        "password1234",
        "admin12345678",
        "changeme1234",
        "123456789012",
    }:
        raise RuntimeError(
            "Default admin passwords are not allowed"
        )
    hashed = hash_password(admin_password)

    db: Session = SessionLocal()
    try:
        existing = db.query(User).filter(User.email == admin_email).first()
        if existing:
            if existing.role != "admin":
                raise RuntimeError(
                    "Cannot promote an existing candidate account to admin."
                )

            existing.password_hash = hashed
            db.add(existing)
            print(f"Updated existing admin user {admin_email}")
        else:
            user = User(
                email=admin_email,
                password_hash=hashed,
                role="admin",
                consent=True,
            )
            db.add(user)
            print(f"Created new admin user {admin_email}")
        db.commit()
    finally:
        db.close()


if __name__ == "__main__":
    upsert_admin()
