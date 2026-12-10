from typing import Dict, List, Optional

from backend.app.core.config import settings

_ner_pipeline = None


def _get_ner_pipeline():
    global _ner_pipeline
    if _ner_pipeline is None:
        from transformers import pipeline

        _ner_pipeline = pipeline(
            "ner",
            model=settings.NER_MODEL_NAME,
            aggregation_strategy="simple",
        )
    return _ner_pipeline


def extract_entities(text: str, enabled: Optional[bool] = None) -> Dict[str, List[str]]:
    """Extract employers (ORG) and locations (LOC) via dslim/bert-base-NER.

    Admin-only informational metadata; never used in scoring.
    """
    is_enabled = settings.NER_ENABLED if enabled is None else enabled
    if not is_enabled or not text or not text.strip():
        return {"employers": [], "locations": [], "enabled": bool(is_enabled)}

    try:
        ner = _get_ner_pipeline()
        raw_entities = ner(text[:4000])
    except Exception as exc:
        return {"employers": [], "locations": [], "enabled": True, "error": str(exc)}

    employers: List[str] = []
    locations: List[str] = []
    seen_org = set()
    seen_loc = set()

    for ent in raw_entities or []:
        group = (ent.get("entity_group") or ent.get("entity") or "").upper()
        word = (ent.get("word") or "").strip().replace("##", "")
        if len(word) < 2:
            continue
        key = word.lower()
        if "ORG" in group and key not in seen_org:
            seen_org.add(key)
            employers.append(word)
        elif "LOC" in group and key not in seen_loc:
            seen_loc.add(key)
            locations.append(word)

    return {"employers": employers, "locations": locations, "enabled": True}
