import re
from typing import Dict, List, Optional

from backend.app.services.parsing import LOW_TEXT_CHAR_THRESHOLD
from backend.app.services.skills import _build_term_regex, extract_skills_from_text, load_base_lexicon

WORD_RE = re.compile(r"[a-z0-9_+#.-]+", re.IGNORECASE)
SKILLS_HEADER_RE = re.compile(r"^(?:technical\s+)?skills\s*:?$", re.IGNORECASE)
EVIDENCE_HEADER_RE = re.compile(r"^(?:experience|work\s+experience|employment|projects|summary|profile)\s*:?$", re.IGNORECASE)
OTHER_HEADER_RE = re.compile(r"^(?:education|certifications|achievements|publications)\s*:?$", re.IGNORECASE)


def _skills_only_in_skills_list(clean_text: str, lex: Dict[str, List[str]]) -> List[str]:
    """Return skills found in a Skills section that have zero mention in Experience/Projects."""
    current = "general"
    skills_lines: List[str] = []
    evidence_lines: List[str] = []

    for raw in clean_text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if SKILLS_HEADER_RE.match(line) or line.lower().startswith("skills:"):
            current = "skills"
            if ":" in line:
                skills_lines.append(line.split(":", 1)[1])
            continue
        if EVIDENCE_HEADER_RE.match(line):
            current = "evidence"
            continue
        if OTHER_HEADER_RE.match(line):
            current = "other"
            continue

        if current == "skills":
            skills_lines.append(line)
        elif current == "evidence":
            evidence_lines.append(line)

    if not skills_lines or not evidence_lines:
        return []
    listed = set(extract_skills_from_text("\n".join(skills_lines), lexicon=lex))
    evidenced = set(extract_skills_from_text("\n".join(evidence_lines), lexicon=lex))
    unsubstantiated = sorted(listed - evidenced)
    return unsubstantiated if len(listed) >= 5 and len(unsubstantiated) == len(listed) else []


def detect_anti_gaming_flags(
    resume_text: str,
    jd_text: str = "",
    hidden_text_findings: Optional[List[str]] = None,
    lexicon: Optional[Dict[str, List[str]]] = None,
) -> List[Dict[str, str]]:
    """Detect non-rejecting review flags with human-readable reasons.

    Flags NEVER auto-reject a candidate; a human always makes the hiring decision.
    """
    flags: List[Dict[str, str]] = []
    clean_text = (resume_text or "").strip()

    # 1. Very low text extraction
    if len(clean_text) < LOW_TEXT_CHAR_THRESHOLD:
        flags.append(
            {
                "code": "very_low_text_extraction",
                "severity": "warning",
                "reason": (
                    f"Extracted only {len(clean_text)} characters "
                    f"(minimum recommended {LOW_TEXT_CHAR_THRESHOLD}); file may be scanned or image-only."
                ),
            }
        )

    # 2. Hidden or white text
    if hidden_text_findings:
        flags.append(
            {
                "code": "hidden_or_white_text",
                "severity": "high",
                "reason": "; ".join(hidden_text_findings),
            }
        )

    # 3. Skill stuffing (skills only in skills list, excessive repetition, or keyword-dump lines)
    if clean_text:
        lex = lexicon or load_base_lexicon()
        detected = extract_skills_from_text(clean_text, lexicon=lex)
        repeated_skills: List[str] = []
        total_skill_hits = 0
        for canonical in detected:
            terms = [canonical] + lex.get(canonical, [])
            hits = sum(len(_build_term_regex(t).findall(clean_text)) for t in terms)
            total_skill_hits += hits
            if hits >= 8:
                repeated_skills.append(f"{canonical} ({hits}x)")

        stuffing_lines = 0
        for line in clean_text.splitlines():
            line_skills = extract_skills_from_text(line, lexicon=lex)
            if len(line_skills) >= 12 and len(line.split()) <= 25:
                stuffing_lines += 1

        list_only_skills = _skills_only_in_skills_list(clean_text, lex)
        total_words = max(len(WORD_RE.findall(clean_text)), 1)
        skill_density = total_skill_hits / total_words

        if repeated_skills or stuffing_lines > 0 or list_only_skills or (total_skill_hits >= 25 and skill_density > 0.25):
            reasons = []
            if list_only_skills:
                reasons.append("skills listed only in Skills section with no experience/project evidence: " + ", ".join(list_only_skills[:8]))
            if repeated_skills:
                reasons.append("high repetition of " + ", ".join(repeated_skills[:5]))
            if stuffing_lines:
                reasons.append(f"{stuffing_lines} dense keyword-dump line(s)")
            if total_skill_hits >= 25 and skill_density > 0.25:
                reasons.append(f"skill density {skill_density:.0%} ({total_skill_hits} hits / {total_words} words)")
            flags.append(
                {
                    "code": "skill_stuffing",
                    "severity": "warning",
                    "reason": "Possible skill stuffing detected: " + "; ".join(reasons),
                }
            )

    # 4. JD pasted into resume
    if clean_text and jd_text:
        jd_words = [w.lower() for w in WORD_RE.findall(jd_text) if len(w) > 1]
        res_words = [w.lower() for w in WORD_RE.findall(clean_text) if len(w) > 1]
        if len(jd_words) >= 12 and len(res_words) >= 12:
            jd_5grams = {" ".join(jd_words[i : i + 5]) for i in range(len(jd_words) - 4)}
            res_5grams = {" ".join(res_words[i : i + 5]) for i in range(len(res_words) - 4)}
            overlap = jd_5grams & res_5grams
            overlap_ratio = len(overlap) / max(len(jd_5grams), 1)

            jd_lines = [ln.strip().lower() for ln in jd_text.splitlines() if len(ln.strip().split()) >= 6]
            res_lower = clean_text.lower()
            verbatim_lines = sum(1 for ln in jd_lines if ln in res_lower)

            if overlap_ratio >= 0.4 or verbatim_lines >= 3:
                flags.append(
                    {
                        "code": "jd_pasted_into_resume",
                        "severity": "high",
                        "reason": (
                            f"High similarity with job description "
                            f"({overlap_ratio:.0%} 5-gram overlap, {verbatim_lines} verbatim line(s))."
                        ),
                    }
                )

    return flags
