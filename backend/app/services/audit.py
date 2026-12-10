import json
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from backend.app.models import AuditLog, User


def log_audit(
    db: Session,
    action: str,
    actor: Optional[User] = None,
    target_type: Optional[str] = None,
    target_id: Optional[Any] = None,
    details: Optional[Dict[str, Any]] = None,
) -> None:
    """Record an audit log entry in the current database session."""
    entry = AuditLog(
        actor_user_id=actor.id if actor else None,
        actor_role=actor.role if actor else None,
        action=action,
        target_type=target_type,
        target_id=str(target_id) if target_id is not None else None,
        details=json.dumps(details) if details is not None else None,
    )
    db.add(entry)
