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
    admin_email = os.getenv("ADMIN_EMAIL", settings.ADMIN_EMAIL)
    admin_password = os.getenv("ADMIN_PASSWORD", settings.ADMIN_PASSWORD)
    hashed = hash_password(admin_password)

    db: Session = SessionLocal()
    try:
        existing = db.query(User).filter(User.email == admin_email).first()
        if existing:
            existing.password_hash = hashed
            existing.role = "admin"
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
