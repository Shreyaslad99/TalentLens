import secrets
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.db import get_db
from backend.app.models import AuditLog, User
from . import schemas, utils

router = APIRouter()


@router.post("/register", response_model=schemas.AuthUserResponse)
def register(req: schemas.RegisterRequest, response: Response, db: Session = Depends(get_db)):
    """Register a new candidate (public registration always forces role='candidate')."""
    if not req.consent:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Consent is required to register")
    existing = db.query(User).filter(User.email == req.email).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered")

    hashed = utils.hash_password(req.password)
    user = User(
        email=req.email,
        password_hash=hashed,
        role="candidate",  # Never allow self-registration as admin
        consent=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    db.add(
        AuditLog(
            actor_user_id=user.id,
            actor_role=user.role,
            action="user_registered",
            target_type="user",
            target_id=str(user.id),
        )
    )
    db.commit()

    access_token = utils.create_access_token({"sub": str(user.id), "role": user.role})
    utils.set_auth_cookies(response, access_token)
    return schemas.AuthUserResponse(id=user.id, email=user.email, role=user.role, message="Registered")


@router.post("/login", response_model=schemas.AuthUserResponse)
def login(req: schemas.LoginRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    """Authenticate an existing user and set HttpOnly JWT + CSRF cookies."""
    lookup = (req.identifier or req.email or "").strip()
    client_ip = request.client.host if request.client else "unknown"
    utils.check_login_rate_limit(
        f"{client_ip}:{lookup.lower()}",
        client_ip=client_ip,
    )

    user = db.query(User).filter(User.email == lookup).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )

    verified, upgraded_hash = utils.verify_and_upgrade_password(
        req.password,
        user.password_hash,
    )

    if not verified:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )

    if upgraded_hash:
        old_hash = user.password_hash

        try:
            updated = db.query(User).filter(
                User.id == user.id,
                User.password_hash == old_hash,
            ).update(
                {User.password_hash: upgraded_hash},
                synchronize_session=False,
            )

            if updated != 1:
                raise HTTPException(
                    status_code=401,
                    detail="Credentials changed. Please log in again.",
                )

            db.commit()

        except Exception:
            db.rollback()
            raise

    token = utils.create_access_token({"sub": str(user.id), "role": user.role})
    utils.set_auth_cookies(response, token)
    return schemas.AuthUserResponse(id=user.id, email=user.email, role=user.role, message="Logged in")


@router.post("/logout")
def logout(response: Response):
    """Clear authentication and CSRF cookies."""
    response.delete_cookie(key="access_token")
    response.delete_cookie(key="csrf_token")
    return {"msg": "Logged out"}


@router.get("/csrf")
def get_csrf_token(request: Request, response: Response):
    """Ensure a csrf_token cookie is issued and return its value."""
    token = request.cookies.get("csrf_token") or secrets.token_urlsafe(24)
    response.set_cookie(
        key="csrf_token",
        value=token,
        httponly=False,
        secure=settings.COOKIE_SECURE,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        samesite="lax",
    )
    return {"csrf_token": token}


@router.get("/session", response_model=schemas.AuthSessionResponse)
def get_session(current_user: Optional[User] = Depends(utils.get_optional_current_user)):
    """Return current authentication state without failing with 401 when signed out."""
    if current_user is None:
        return schemas.AuthSessionResponse(authenticated=False, user=None)
    return schemas.AuthSessionResponse(
        authenticated=True,
        user=schemas.AuthUserResponse(id=current_user.id, email=current_user.email, role=current_user.role),
    )


@router.get("/me", response_model=schemas.AuthUserResponse)
def get_me(current_user: User = Depends(utils.get_current_user)):
    """Return currently authenticated user info."""
    return schemas.AuthUserResponse(id=current_user.id, email=current_user.email, role=current_user.role)
