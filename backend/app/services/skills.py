import json
import os
import re
from typing import Dict, List, Optional

from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.models import AppSetting

DEFAULT_LEXICON_PATH = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "data", "skill_lexicon.json")
)


def load_base_lexicon() -> Dict[str, List[str]]:
    """Load default canonical skill -> aliases mapping from JSON."""
    with open(DEFAULT_LEXICON_PATH, "r", encoding="utf-8") as f:
        raw = json.load(f)
    return _normalize_lexicon(raw)


def _normalize_lexicon(raw: Dict[str, List[str]]) -> Dict[str, List[str]]:
    normalized: Dict[str, List[str]] = {}
    for canonical, aliases in raw.items():
        c = canonical.strip().lower()
        if not c:
            continue
        clean_aliases = []
        for a in (aliases or []):
            a_norm = a.strip().lower()
            if a_norm and a_norm != c and a_norm not in clean_aliases:
                clean_aliases.append(a_norm)
        normalized[c] = clean_aliases
    return normalized


def get_active_lexicon(db: Optional[Session] = None) -> Dict[str, List[str]]:
    """Return active lexicon (DB override in AppSetting if present, else base file)."""
    if db is not None:
        row = db.query(AppSetting).filter(AppSetting.key == "skill_lexicon").first()
        if row and row.value:
            try:
                return _normalize_lexicon(json.loads(row.value))
            except Exception:
                pass
    return load_base_lexicon()


def _build_term_regex(term: str) -> re.Pattern:
    """Compile a boundary-aware regex handling symbols like c++, c#, node.js, .net, ci/cd."""
    escaped = re.escape(term.strip().lower())
    return re.compile(rf"(?<![A-Za-z0-9_]){escaped}(?![A-Za-z0-9_+#])", re.IGNORECASE)


def canonicalize_skill(skill: str, lexicon: Optional[Dict[str, List[str]]] = None) -> str:
    """Resolve an arbitrary skill name or alias to its canonical lower-case name."""
    lex = lexicon or load_base_lexicon()
    s = skill.strip().lower()
    if s in lex:
        return s
    for canonical, aliases in lex.items():
        if s in aliases:
            return canonical
    return s


def extract_skills_from_text(
    text: str,
    lexicon: Optional[Dict[str, List[str]]] = None,
    extra_skills: Optional[List[str]] = None,
) -> List[str]:
    """Return sorted list of canonical skills found in text."""
    if not text:
        return []
    lex = dict(lexicon or load_base_lexicon())
    for s in extra_skills or []:
        c = canonicalize_skill(s, lex)
        if c and c not in lex:
            lex[c] = []

    found = set()
    for canonical, aliases in lex.items():
        terms = [canonical] + aliases
        for term in terms:
            if _build_term_regex(term).search(text):
                found.add(canonical)
                break
    return sorted(found)


def evaluate_skill_match(
    resume_text: str,
    job_skills: List[Dict[str, object]],
    lexicon: Optional[Dict[str, List[str]]] = None,
    must_have_weight: Optional[float] = None,
    nice_to_have_weight: Optional[float] = None,
) -> Dict[str, object]:
    """Compare resume text against job skills (each dict has skill_name, must_have).

    Returns coverage percentages (0-100), ratio string, matched/missing/extra skills, and flags.
    """
    lex = lexicon or load_base_lexicon()
    mh_w = must_have_weight if must_have_weight is not None else settings.MUST_HAVE_WEIGHT
    nh_w = nice_to_have_weight if nice_to_have_weight is not None else settings.NICE_TO_HAVE_WEIGHT

    required_names = [str(item["skill_name"]) for item in job_skills if item.get("skill_name")]
    found_in_resume = set(extract_skills_from_text(resume_text, lexicon=lex, extra_skills=required_names))

    matched_must_have: List[str] = []
    missing_must_have: List[str] = []
    matched_nice_to_have: List[str] = []
    missing_nice_to_have: List[str] = []
    required_canonicals = set()

    total_weight = 0.0
    matched_weight = 0.0

    for item in job_skills:
        raw_name = str(item.get("skill_name", "")).strip()
        if not raw_name:
            continue
        canonical = canonicalize_skill(raw_name, lex)
        required_canonicals.add(canonical)
        is_must = bool(item.get("must_have", False))
        w = mh_w if is_must else nh_w
        total_weight += w
        if canonical in found_in_resume:
            matched_weight += w
            if is_must:
                matched_must_have.append(raw_name)
            else:
                matched_nice_to_have.append(raw_name)
        else:
            if is_must:
                missing_must_have.append(raw_name)
            else:
                missing_nice_to_have.append(raw_name)

    total_must = len(matched_must_have) + len(missing_must_have)
    must_have_coverage = (
        round((len(matched_must_have) / total_must) * 100.0, 2) if total_must > 0 else 100.0
    )
    must_have_ratio = f"{len(matched_must_have)}/{total_must}"
    skill_coverage = (
        round((matched_weight / total_weight) * 100.0, 2) if total_weight > 0 else 100.0
    )
    extra_skills = sorted(found_in_resume - required_canonicals)

    return {
        "skill_coverage": skill_coverage,
        "must_have_coverage": must_have_coverage,
        "must_have_ratio": must_have_ratio,
        "matched_skills": matched_must_have + matched_nice_to_have,
        "missing_skills": missing_must_have + missing_nice_to_have,
        "matched_must_have": matched_must_have,
        "missing_must_have": missing_must_have,
        "matched_nice_to_have": matched_nice_to_have,
        "missing_nice_to_have": missing_nice_to_have,
        "extra_skills": extra_skills,
        "has_missing_must_have": len(missing_must_have) > 0,
        "detected_resume_skills": sorted(found_in_resume),
    }


def suggest_skills_from_jd(
    jd_text: str,
    db: Optional[Session] = None,
) -> List[Dict[str, object]]:
    """Auto-suggest skills from JD text with heuristic must-have tagging for admin confirmation."""
    lex = get_active_lexicon(db)
    detected = extract_skills_from_text(jd_text, lexicon=lex)
    lower_lines = [ln.strip().lower() for ln in jd_text.splitlines() if ln.strip()]
    must_cues = ("must", "required", "mandatory", "essential", "need")

    suggestions: List[Dict[str, object]] = []
    for skill in detected:
        terms = [skill] + lex.get(skill, [])
        is_must = False
        for ln in lower_lines:
            if any(_build_term_regex(t).search(ln) for t in terms) and any(cue in ln for cue in must_cues):
                is_must = True
                break
        suggestions.append({"skill_name": skill, "must_have": is_must})
    return suggestions
