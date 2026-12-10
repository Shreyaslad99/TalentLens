import secrets
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from typing import Deque, Dict, Optional

from fastapi import Depends, HTTPException, Request, Response, status
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.db import get_db
from backend.app.models import User

pwd_context = CryptContext(schemes=["sha256_crypt"], deprecated="auto")

# Sliding window login attempts tracker: key -> deque of UTC timestamps
_login_attempts: Dict[str, Deque[datetime]] = defaultdict(deque)


def reset_rate_limits() -> None:
    """Clear in-memory rate limit buckets (used in tests)."""
    _login_attempts.clear()


def check_login_rate_limit(key: str) -> None:
    """Enforce LOGIN_RATE_LIMIT_PER_MIN per identifier/IP."""
    limit = settings.LOGIN_RATE_LIMIT_PER_MIN
    if limit <= 0:
        return
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(minutes=1)
    bucket = _login_attempts[key]
    while bucket and bucket[0] < cutoff:
        bucket.popleft()
    if len(bucket) >= limit:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many login attempts. Please wait a minute and try again.",
        )
    bucket.append(now)


def hash_password(password: str) -> str:
    """Hash a plain-text password."""
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain-text password against its stored hash."""
    return pwd_context.verify(plain_password, hashed_password)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """Create a signed HS256 JWT access token."""
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm="HS256")


def set_auth_cookies(response: Response, access_token: str) -> str:
    """Set HttpOnly JWT access_token cookie and readable csrf_token cookie."""
    csrf_token = secrets.token_urlsafe(24)
    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        samesite="lax",
    )
    response.set_cookie(
        key="csrf_token",
        value=csrf_token,
        httponly=False,
        secure=settings.COOKIE_SECURE,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        samesite="lax",
    )
    return csrf_token


def verify_csrf(request: Request) -> None:
    """Validate double-submit CSRF header against csrf_token cookie on unsafe requests."""
    if not settings.CSRF_ENABLED:
        return
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return
    if not request.cookies.get("access_token"):
        return
    cookie_token = request.cookies.get("csrf_token")
    header_token = request.headers.get("X-CSRF-Token")
    if not cookie_token or not header_token or not secrets.compare_digest(cookie_token, header_token):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid or missing CSRF token")


def _resolve_user_from_token(token: Optional[str], db: Session) -> tuple[Optional[User], str]:
    """Decode an access token and return (user, error_detail)."""
    if not token:
        return None, "Not authenticated"
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
        user_id: Optional[str] = payload.get("sub")
        role: Optional[str] = payload.get("role")
        if user_id is None or role is None:
            return None, "Invalid token"
        parsed_id = int(user_id)
    except (JWTError, ValueError):
        return None, "Invalid token"
    user = db.query(User).filter(User.id == parsed_id).first()
    if user is None:
        return None, "User not found"
    return user, ""


def get_optional_current_user(request: Request, db: Session = Depends(get_db)) -> Optional[User]:
    """Return the authenticated user if a valid access_token cookie is present, else None."""
    user, _ = _resolve_user_from_token(request.cookies.get("access_token"), db)
    if user is not None:
        verify_csrf(request)
    return user


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    """Return the authenticated user from the HttpOnly access_token cookie."""
    user, error_detail = _resolve_user_from_token(request.cookies.get("access_token"), db)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=error_detail)
    verify_csrf(request)
    return user


def require_admin(current_user: User = Depends(get_current_user)) -> User:
    """Shared dependency enforcing authenticated admin access (401 unauth, 403 non-admin)."""
    if current_user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admins only")
    return current_user
