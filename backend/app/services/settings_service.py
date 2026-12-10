import json
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.models import AppSetting, utcnow
from backend.app.services.scoring import DEFAULT_PROFILE_WEIGHTS, DEFAULT_REQUIREMENT_WEIGHTS
from backend.app.services.skills import load_base_lexicon

EDITABLE_SETTING_KEYS = {
    "semantic_weight",
    "skill_weight",
    "must_have_weight",
    "nice_to_have_weight",
    "strong_threshold",
    "partial_threshold",
    "model_tier",
    "retention_days",
    "skill_lexicon",
    "requirement_weights",
    "profile_weights",
}


def get_runtime_settings(db: Optional[Session] = None) -> Dict[str, Any]:
    """Return effective scoring, model, retention, and lexicon settings."""
    cfg: Dict[str, Any] = {
        "semantic_weight": settings.SEMANTIC_WEIGHT,
        "skill_weight": settings.SKILL_WEIGHT,
        "must_have_weight": settings.MUST_HAVE_WEIGHT,
        "nice_to_have_weight": settings.NICE_TO_HAVE_WEIGHT,
        "strong_threshold": settings.STRONG_THRESHOLD,
        "partial_threshold": settings.PARTIAL_THRESHOLD,
        "model_tier": settings.MODEL_TIER,
        "scorer_backend": settings.SCORER_BACKEND,
        "retention_days": settings.RETENTION_DAYS,
        "skill_lexicon": load_base_lexicon(),
        "requirement_weights": dict(DEFAULT_REQUIREMENT_WEIGHTS),
        "profile_weights": {k: dict(v) for k, v in DEFAULT_PROFILE_WEIGHTS.items()},
    }
    if db is None:
        return cfg

    rows = db.query(AppSetting).all()
    for row in rows:
        if row.key in EDITABLE_SETTING_KEYS:
            try:
                cfg[row.key] = json.loads(row.value)
            except Exception:
                pass
    return cfg


def update_runtime_settings(db: Session, updates: Dict[str, Any]) -> Dict[str, Any]:
    """Persist validated settings overrides in AppSetting."""
    for key, val in updates.items():
        if key not in EDITABLE_SETTING_KEYS:
            continue
        row = db.query(AppSetting).filter(AppSetting.key == key).first()
        encoded = json.dumps(val)
        if row:
            row.value = encoded
            row.updated_at = utcnow()
        else:
            db.add(AppSetting(key=key, value=encoded, updated_at=utcnow()))
    db.commit()
    return get_runtime_settings(db)
