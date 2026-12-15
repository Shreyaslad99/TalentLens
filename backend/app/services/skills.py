import json
import os
import re
import math

from functools import lru_cache
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.models import AppSetting


# ============================================================
# FILE PATHS
# ============================================================

DATA_DIR = os.path.abspath(
    os.path.join(
        os.path.dirname(__file__),
        "..",
        "data",
    )
)

DEFAULT_LEXICON_PATH = os.path.join(
    DATA_DIR,
    "skill_lexicon.json",
)

RELATIONSHIPS_PATH = os.path.join(
    DATA_DIR,
    "skill_relationships.json",
)


# ============================================================
# CONFIGURATION
# ============================================================

EXACT_MATCH_SCORE = 1.0

SKILLS_LIST_SCORE = 0.15

GENERAL_MENTION_SCORE = 0.20

PRACTICAL_EVIDENCE_SCORE = 1.0

LEARNING_SCORE = 0.30

BASIC_KNOWLEDGE_SCORE = 0.45

MATCH_THRESHOLD = 0.65

PARTIAL_MATCH_THRESHOLD = 0.25


# ============================================================
# CONTEXT PATTERNS
# ============================================================

ACTION_RE = re.compile(
    r"\b("
    r"built|developed|implemented|designed|deployed|"
    r"created|managed|maintained|configured|"
    r"integrated|automated|optimized|optimised|"
    r"trained|tested|evaluated|analyzed|analysed|"
    r"processed|migrated|engineered|architected|"
    r"delivered|executed|administered|"
    r"prepared|performed|conducted|"
    r"utilized|utilised|used|worked with|"
    r"programmed|debugged|resolved|"
    r"monitored|led|operated|"
    r"reconciled|forecasted|audited|"
    r"recruited|negotiated|manufactured|"
    r"wrote|authored|documented|refactored|"
    r"containerized|containerised|"
    r"orchestrated|provisioned|secured|"
    r"validated|verified|benchmarked|"
    r"fine-tuned|finetuned|customized|customised|"
    r"troubleshot|diagnosed|repaired|"
    r"calculated|visualized|visualised|"
    r"modelled|modeled|implemented|"
    r"extracted|transformed|loaded|"
    r"queried|designed|assembled|"
    r"installed|upgraded|configured|"
    r"supervised|coordinated|reviewed"
    r")\b",
    re.IGNORECASE,
)


NEGATION_RE = re.compile(
    r"\b("
    r"no experience(?: with| in)?|"
    r"not experienced(?: with| in)?|"
    r"never used|"
    r"never worked with|"
    r"not familiar with|"
    r"unfamiliar with|"
    r"without experience(?: with| in)?|"
    r"lack(?:ing|s)? experience(?: with| in)?|"
    r"do not know|"
    r"does not know|"
    r"have not used|"
    r"has not used|"
    r"not proficient in|"
    r"no knowledge of"
    r")\b",
    re.IGNORECASE,
)

LEARNING_RE = re.compile(
    r"\b("
    r"currently learning|"
    r"actively learning|"
    r"still learning|"
    r"just started learning|"
    r"started learning|"
    r"beginner in|"
    r"beginner level|"
    r"planning to learn|"
    r"interested in learning|"
    r"want to learn|"
    r"learning how to use|"
    r"in the process of learning|"
    r"currently studying|"
    r"currently exploring|"
    r"starting to learn|"
    r"self studying|"
    r"self-studying"
    r")\b",
    re.IGNORECASE,
)

BASIC_RE = re.compile(
    r"\b("
    r"basic knowledge|"
    r"basic understanding|"
    r"basic familiarity|"
    r"theoretical knowledge|"
    r"limited experience|"
    r"introductory knowledge|"
    r"familiar with|"
    r"exposure to|"
    r"fundamentals of"
    r")\b",
    re.IGNORECASE,
)


PRACTICAL_SECTION_NAMES = {
    "experience",
    "work experience",
    "professional experience",
    "employment",
    "employment history",
    "internships",
    "internship experience",
    "projects",
    "academic projects",
    "personal projects",
    "professional projects",
    "research experience",
    "work history",
}


SKILL_SECTION_NAMES = {
    "skills",
    "technical skills",
    "core skills",
    "key skills",
    "competencies",
    "core competencies",
    "technical competencies",
    "tools",
    "technologies",
    "programming languages",
    "technical proficiencies",
}


OTHER_SECTION_NAMES = {
    "summary",
    "profile",
    "professional summary",
    "objective",
    "career objective",
    "education",
    "certifications",
    "certificates",
    "achievements",
    "publications",
    "awards",
    "interests",
    "languages",
    "training",
    "coursework",
    "relevant coursework",
}


ALL_SECTION_NAMES = (
    PRACTICAL_SECTION_NAMES
    | SKILL_SECTION_NAMES
    | OTHER_SECTION_NAMES
)


# Ambiguous short skills should not match
# ordinary English words without context.

AMBIGUOUS_TERMS = {
    "c",
    "r",
    "go",
    "ai",
    "ml",
    "bi",
    "vit",
    "rip",
    "ts",
    "js",
    "py",
    "tf",
    "ann",
    "soc",
    "ips",
    "ids",
    "cam",
    "cad",
    "cae",
    "ros",
    "spi",
    "sem",
    "cro",
    "cdc",
    "dba",
    "qa",
    "iam",
}


TECH_CONTEXT_RE = re.compile(
    r"\b("
    r"programming|language|languages|"
    r"software|developer|development|"
    r"coding|compiler|framework|"
    r"technical|technology|technologies|"
    r"python|java|javascript|"
    r"embedded|algorithm|engineering|"
    r"computer|machine learning|"
    r"data science|network|security|"
    r"database|analytics|model"
    r")\b",
    re.IGNORECASE,
)


# ============================================================
# LEXICON LOADING
# ============================================================

def _normalize_lexicon(
    raw: Dict[str, List[str]],
) -> Dict[str, List[str]]:

    normalized = {}

    for canonical, aliases in raw.items():

        canonical_name = str(
            canonical
        ).strip().lower()

        if not canonical_name:
            continue

        if not isinstance(aliases, list):
            aliases = []

        clean_aliases = []

        for alias in aliases:

            alias_name = str(
                alias
            ).strip().lower()

            if not alias_name:
                continue

            if alias_name == canonical_name:
                continue

            if alias_name not in clean_aliases:
                clean_aliases.append(alias_name)

        normalized[canonical_name] = clean_aliases

    return normalized


@lru_cache(maxsize=4)
def _load_lexicon_cached(
    modified_time: float,
) -> Dict[str, List[str]]:

    with open(
        DEFAULT_LEXICON_PATH,
        "r",
        encoding="utf-8",
    ) as file:

        raw = json.load(file)

    return _normalize_lexicon(raw)


def load_base_lexicon() -> Dict[str, List[str]]:

    modified_time = os.path.getmtime(
        DEFAULT_LEXICON_PATH
    )

    cached = _load_lexicon_cached(
        modified_time
    )

    return {
        key: list(value)
        for key, value in cached.items()
    }


def get_active_lexicon(
    db: Optional[Session] = None,
) -> Dict[str, List[str]]:

    base_lexicon = load_base_lexicon()

    if db is None:
        return base_lexicon

    row = (
        db.query(AppSetting)
        .filter(
            AppSetting.key == "skill_lexicon"
        )
        .first()
    )

    if row and row.value:

        try:

            custom = _normalize_lexicon(
                json.loads(row.value)
            )

            # Preserve expanded base skills while
            # allowing administrator overrides.

            base_lexicon.update(custom)

        except (
            ValueError,
            TypeError,
            AttributeError,
        ):
            pass

    return base_lexicon


# ============================================================
# RELATED SKILL LOADING
# ============================================================

@lru_cache(maxsize=4)
def _load_relationships_cached(
    modified_time: float,
) -> Dict[str, Dict[str, float]]:

    with open(
        RELATIONSHIPS_PATH,
        "r",
        encoding="utf-8",
    ) as file:

        raw = json.load(file)

    relationships = {}

    for parent, children in raw.items():

        if not isinstance(children, dict):
            continue

        parent_name = str(
            parent
        ).strip().lower()

        if not parent_name:
            continue

        relationships[parent_name] = {}

        for child, weight in children.items():

            child_name = str(
                child
            ).strip().lower()

            try:
                weight = float(weight)
            except (ValueError, TypeError):
                continue

            if not math.isfinite(weight):
                continue

            if not child_name:
                continue

            if child_name == parent_name:
                continue

            relationships[parent_name][
                child_name
            ] = max(
                0.0,
                min(1.0, weight),
            )

    return relationships


def load_skill_relationships():

    relationships = {}

    if os.path.isfile(RELATIONSHIPS_PATH):
        modified_time = os.path.getmtime(
            RELATIONSHIPS_PATH
        )

        relationships = {
            key: dict(values)
            for key, values in
            _load_relationships_cached(
                modified_time
            ).items()
        }

    transferable = {
        "fastapi": {
            "flask": 0.45,
            "django": 0.40,
        },
        "flask": {
            "fastapi": 0.45,
            "django": 0.40,
        },
        "postgres": {
            "mysql": 0.50,
            "sqlite": 0.35,
            "sql": 0.30,
        },
        "mysql": {
            "postgres": 0.50,
            "sqlite": 0.35,
            "sql": 0.30,
        },
        "pytest": {
            "unittest": 0.50,
        },
        "unittest": {
            "pytest": 0.50,
        },
    }

    for required, alternatives in transferable.items():
        target = relationships.setdefault(required, {})

        for related, weight in alternatives.items():
            target.setdefault(related, weight)

    return relationships


# ============================================================
# REGEX MATCHING
# ============================================================

@lru_cache(maxsize=8192)
def _build_term_regex(
    term: str,
) -> re.Pattern:

    normalized = str(
        term
    ).strip().lower()

    if not normalized:
        return re.compile(r"(?!)")

    escaped = re.escape(normalized)

    escaped = escaped.replace(
        r"\ ",
        r"\s+",
    )

    return re.compile(
        rf"(?<![\w+#])"
        rf"{escaped}"
        rf"(?![\w+#])",
        re.IGNORECASE,
    )


def canonicalize_skill(
    skill: str,
    lexicon: Optional[
        Dict[str, List[str]]
    ] = None,
) -> str:

    lex = (
        lexicon
        if lexicon is not None
        else load_base_lexicon()
    )

    normalized = str(
        skill
    ).strip().lower()

    if normalized in lex:
        return normalized

    for canonical, aliases in lex.items():

        if normalized in aliases:
            return canonical

    return normalized


def _get_skill_terms(
    skill: str,
    lexicon: Dict[str, List[str]],
) -> List[str]:

    canonical = canonicalize_skill(
        skill,
        lexicon,
    )

    return list(
        dict.fromkeys(
            [canonical]
            + lexicon.get(canonical, [])
        )
    )


# ============================================================
# RESUME SECTION PARSING
# ============================================================

def _parse_resume_lines(
    text: str,
) -> List[Dict[str, str]]:

    results = []

    section = "general"

    for raw in (text or "").splitlines():

        line = raw.strip()

        if not line:
            continue

        line = re.sub(
            r"^[\s•*\-]+",
            "",
            line,
        ).strip()

        if not line:
            continue

        header = line.rstrip(
            ":"
        ).strip().lower()

        if header in ALL_SECTION_NAMES:

            section = header

            continue

        # Support inline section headers:
        # Technical Skills: Python, Java, SQL

        if ":" in line:

            prefix, content = line.split(
                ":",
                1,
            )

            prefix = prefix.strip().lower()

            if prefix in ALL_SECTION_NAMES:

                section = prefix

                line = content.strip()

                if not line:
                    continue

        results.append(
            {
                "section": section,
                "text": line,
            }
        )

    return results


# ============================================================
# AMBIGUOUS TERM VALIDATION
# ============================================================

def _valid_term_context(
    term: str,
    line: str,
    match: re.Match,
    section: str = "general",
) -> bool:

    normalized = term.lower().strip()

    if normalized not in AMBIGUOUS_TERMS:
        return True

    original = match.group(0)

    # C and R require strong language context.

    if normalized in {"c", "r"}:

        if original not in {"C", "R"}:
            return False

        if section in SKILL_SECTION_NAMES:
            return True

        return bool(
            TECH_CONTEXT_RE.search(line)
        )

    # Go is a common English verb.

    if normalized == "go":

        if original != "Go":
            return False

        if section in SKILL_SECTION_NAMES:
            return True

        return bool(
            re.search(
                r"\b("
                r"go programming|"
                r"go language|"
                r"golang|"
                r"written in go|"
                r"developed in go|"
                r"using go"
                r")\b",
                line,
                re.IGNORECASE,
            )
        )

    # VIT can also be an institution name.

    if normalized == "vit":

        return bool(
            re.search(
                r"\b("
                r"vision transformer|"
                r"vit model|"
                r"vit architecture"
                r")\b",
                line,
                re.IGNORECASE,
            )
        )

    # Short acronyms require uppercase
    # spelling and supporting context.

    if original.isupper():

        if section in SKILL_SECTION_NAMES:
            return True

        return bool(
            TECH_CONTEXT_RE.search(line)
        )

    return False


# ============================================================
# CONTEXT AND NEGATION
# ============================================================

CLAUSE_BOUNDARY_RE = re.compile(
    r"[;!?]"
    r"|\.(?=\s|$)"
    r"|\b(?:but|however|whereas|although|while)\b"
    r"|(?:,\s*|\band\s+)(?="
    r"currently|actively|still learning|"
    r"basic knowledge|basic understanding|"
    r"no experience|never used|not familiar|"
    r"assisted|helped|supported|observed|shadowed|"
    r"developed|built|implemented|deployed|"
    r"designed|wrote|created|managed|used\b"
    r")",
    re.IGNORECASE,
)


def _local_context(
    line: str,
    start: int,
    end: int,
) -> str:

    left = line[:start]
    right = line[end:]

    left_parts = CLAUSE_BOUNDARY_RE.split(left)
    right_parts = CLAUSE_BOUNDARY_RE.split(right)

    return (
        left_parts[-1][-120:]
        + line[start:end]
        + right_parts[0][:50]
    )


def _is_negated(
    line: str,
    start: int,
    end: int,
) -> bool:

    prefix = CLAUSE_BOUNDARY_RE.split(
        line[:start]
    )[-1][-120:]

    if NEGATION_RE.search(prefix):
        return True

    suffix = CLAUSE_BOUNDARY_RE.split(
        line[end:]
    )[0][:50]

    if re.match(
        r"\s*[:\-]?\s*"
        r"(?:not known|not learned|"
        r"no experience|not used)\b",
        suffix,
        re.IGNORECASE,
    ):
        return True

    return False


ASSISTED_WORK_RE = re.compile(
    r"\b(assisted|helped|supported|participated in|"
    r"contributed to|worked under supervision)\b",
    re.IGNORECASE,
)

OBSERVATION_RE = re.compile(
    r"\b(observed|shadowed|watched demonstrations of|"
    r"observed demonstrations of)\b",
    re.IGNORECASE,
)


def _context_score(
    line: str,
    section: str,
    start: int,
    end: int,
) -> tuple[float, str]:

    if _is_negated(
        line,
        start,
        end,
    ):
        return 0.0, "negated"

    context = _local_context(
        line,
        start,
        end,
    )

    if LEARNING_RE.search(context):

        return (
            LEARNING_SCORE,
            "learning",
        )

    if BASIC_RE.search(context):

        return (
            BASIC_KNOWLEDGE_SCORE,
            "basic_knowledge",
        )

    if section in SKILL_SECTION_NAMES:

        return (
            SKILLS_LIST_SCORE,
            "skills_list",
        )

    if OBSERVATION_RE.search(context):
        return 0.40, "observed_work"

    if ASSISTED_WORK_RE.search(context):
        return 0.80, "experience_or_project"

    if ACTION_RE.search(context):

        return (
            PRACTICAL_EVIDENCE_SCORE,
            "practical_evidence",
        )

    if section in PRACTICAL_SECTION_NAMES:

        # A section heading alone does not prove practical use.
        return (
            0.35,
            "general_mention",
        )

    return (
        GENERAL_MENTION_SCORE,
        "general_mention",
    )


# ============================================================
# DIRECT SKILL EVIDENCE
# ============================================================

def _find_direct_evidence(
    skill: str,
    resume_lines: List[Dict[str, str]],
    lexicon: Dict[str, List[str]],
) -> Dict[str, Any]:

    canonical = canonicalize_skill(
        skill,
        lexicon,
    )

    terms = _get_skill_terms(
        canonical,
        lexicon,
    )

    best = {
        "skill": canonical,
        "score": 0.0,
        "match_type": "missing",
        "context_type": "missing",
        "matched_term": None,
        "evidence": None,
        "section": None,
    }

    for item in resume_lines:

        line = item["text"]

        section = item["section"]

        for term in terms:

            pattern = _build_term_regex(
                term
            )

            for match in pattern.finditer(
                line
            ):

                if not _valid_term_context(
                    term,
                    line,
                    match,
                    section,
                ):
                    continue

                score, context_type = (
                    _context_score(
                        line,
                        section,
                        match.start(),
                        match.end(),
                    )
                )

                if score <= best["score"]:
                    continue

                match_type = (
                    "exact"
                    if term == canonical
                    else "alias"
                )

                best = {
                    "skill": canonical,
                    "score": round(score, 4),
                    "match_type": match_type,
                    "context_type": context_type,
                    "matched_term": match.group(0),
                    "evidence": line,
                    "section": section,
                }

                if score >= EXACT_MATCH_SCORE:
                    return best

    return best


# ============================================================
# EXACT + RELATED SKILL MATCHING
# ============================================================

def evaluate_skill_evidence(
    skill: str,
    resume_text: str,
    lexicon: Optional[
        Dict[str, List[str]]
    ] = None,
    resume_lines: Optional[
        List[Dict[str, str]]
    ] = None,
    relationships: Optional[
        Dict[str, Dict[str, float]]
    ] = None,
    evidence_cache: Optional[
        Dict[str, Dict[str, Any]]
    ] = None,
) -> Dict[str, Any]:

    lex = (
        lexicon
        if lexicon is not None
        else load_base_lexicon()
    )

    lines = (
        resume_lines
        if resume_lines is not None
        else _parse_resume_lines(
            resume_text
        )
    )

    relations = (
        relationships
        if relationships is not None
        else load_skill_relationships()
    )

    cache = (
        evidence_cache
        if evidence_cache is not None
        else {}
    )

    canonical = canonicalize_skill(
        skill,
        lex,
    )

    def direct_evidence(name):

        name = canonicalize_skill(
            name,
            lex,
        )

        if name not in cache:

            cache[name] = (
                _find_direct_evidence(
                    name,
                    lines,
                    lex,
                )
            )

        return cache[name]

    best = dict(
        direct_evidence(canonical)
    )

    if best["score"] >= 1.0:
        return best

    related_skills = relations.get(
        canonical,
        {},
    )

    for related, relationship_weight in (
        related_skills.items()
    ):

        related_evidence = (
            direct_evidence(related)
        )

        # Related skills receive credit
        # only from practical evidence.

        if related_evidence[
            "context_type"
        ] not in {
            "practical_evidence",
            "experience_or_project",
        }:
            continue

        related_score = (
            related_evidence["score"]
            * relationship_weight
        )

        if related_score <= best["score"]:
            continue

        best = {
            "skill": canonical,
            "score": round(
                related_score,
                4,
            ),
            "match_type": "related",
            "context_type": (
                related_evidence[
                    "context_type"
                ]
            ),
            "matched_term": (
                related_evidence[
                    "matched_term"
                ]
            ),
            "related_skill": related,
            "evidence": (
                related_evidence[
                    "evidence"
                ]
            ),
            "section": (
                related_evidence[
                    "section"
                ]
            ),
        }

    return best


# ============================================================
# EXTRACT SKILLS FROM TEXT
# ============================================================

def extract_skills_from_text(
    text: str,
    lexicon: Optional[
        Dict[str, List[str]]
    ] = None,
    extra_skills: Optional[
        List[str]
    ] = None,
) -> List[str]:

    if not text:
        return []

    lex = dict(
        lexicon
        if lexicon is not None
        else load_base_lexicon()
    )

    for skill in extra_skills or []:

        canonical = canonicalize_skill(
            skill,
            lex,
        )

        if canonical:

            lex.setdefault(
                canonical,
                [],
            )

    resume_lines = _parse_resume_lines(
        text
    )

    detected = set()

    for canonical, aliases in lex.items():

        terms = [canonical] + aliases

        found = False

        for item in resume_lines:

            line = item["text"]

            section = item["section"]

            for term in terms:

                pattern = _build_term_regex(
                    term
                )

                for match in pattern.finditer(
                    line
                ):

                    if not _valid_term_context(
                        term,
                        line,
                        match,
                        section,
                    ):
                        continue

                    if _is_negated(
                        line,
                        match.start(),
                        match.end(),
                    ):
                        continue

                    detected.add(
                        canonical
                    )

                    found = True

                    break

                if found:
                    break

            if found:
                break

    return sorted(detected)


# ============================================================
# ALTERNATIVE SKILL REQUIREMENTS
# ============================================================

def _split_skill_alternatives(
    skill_name: str,
) -> List[str]:

    alternatives = re.split(
        r"\s+\bor\b\s+|\s+/\s+",
        skill_name,
        flags=re.IGNORECASE,
    )

    return [
        item.strip()
        for item in alternatives
        if item.strip()
    ]


def _evaluate_requirement_skill(
    skill_name: str,
    resume_text: str,
    lexicon: Dict[str, List[str]],
    resume_lines: List[Dict[str, str]],
    relationships: Dict[
        str,
        Dict[str, float],
    ],
    evidence_cache: Dict[
        str,
        Dict[str, Any],
    ],
) -> Dict[str, Any]:

    # A canonical skill containing "and"
    # should not be split.
    #
    # Example: data structures and algorithms.

    canonical = canonicalize_skill(
        skill_name,
        lexicon,
    )

    if canonical in lexicon:

        alternatives = [skill_name]

    else:

        alternatives = (
            _split_skill_alternatives(
                skill_name
            )
        )

    results = []

    for alternative in alternatives:

        canonical_alt = (
            canonicalize_skill(
                alternative,
                lexicon,
            )
        )

        if canonical_alt in lexicon:

            required_parts = [
                alternative
            ]

        else:

            required_parts = [
                part.strip()
                for part in re.split(
                    r"\s+\band\b\s+",
                    alternative,
                    flags=re.IGNORECASE,
                )
                if part.strip()
            ]

        part_results = []

        for part in required_parts:

            evidence = (
                evaluate_skill_evidence(
                    skill=part,
                    resume_text=resume_text,
                    lexicon=lexicon,
                    resume_lines=resume_lines,
                    relationships=relationships,
                    evidence_cache=evidence_cache,
                )
            )

            part_results.append(
                evidence
            )

        if not part_results:
            continue

        if len(part_results) == 1:

            result = dict(
                part_results[0]
            )

        else:

            # AND requirements need
            # evidence for every component.

            score = min(
                part["score"]
                for part in part_results
            )

            result = {
                "skill": alternative,
                "score": round(score, 4),
                "match_type": "combined",
                "context_type": "combined",
                "matched_term": None,
                "evidence": None,
                "section": None,
                "components": part_results,
            }

        results.append(result)

    if not results:

        return {
            "skill": skill_name,
            "score": 0.0,
            "match_type": "missing",
            "context_type": "missing",
            "matched_term": None,
            "evidence": None,
            "section": None,
        }

    best = max(
        results,
        key=lambda item: item["score"],
    )

    best = dict(best)

    best["required_skill"] = skill_name

    return best


# ============================================================
# MAIN SKILL SCORING FUNCTION
# ============================================================

def evaluate_skill_match(
    resume_text: str,
    job_skills: List[Dict[str, object]],
    lexicon: Optional[
        Dict[str, List[str]]
    ] = None,
    must_have_weight: Optional[
        float
    ] = None,
    nice_to_have_weight: Optional[
        float
    ] = None,
) -> Dict[str, object]:

    lex = (
        lexicon
        if lexicon is not None
        else load_base_lexicon()
    )

    mh_w = (
        must_have_weight
        if must_have_weight is not None
        else settings.MUST_HAVE_WEIGHT
    )

    nh_w = (
        nice_to_have_weight
        if nice_to_have_weight is not None
        else settings.NICE_TO_HAVE_WEIGHT
    )

    mh_w = max(0.0, float(mh_w))

    nh_w = max(0.0, float(nh_w))

    resume_lines = _parse_resume_lines(
        resume_text
    )

    relationships = (
        load_skill_relationships()
    )

    evidence_cache = {}

    # Deduplicate job requirements.
    # A mandatory requirement takes priority.

    unique_requirements = {}

    for item in job_skills or []:

        raw_name = str(
            item.get(
                "skill_name",
                "",
            )
        ).strip()

        if not raw_name:
            continue

        canonical = canonicalize_skill(
            raw_name,
            lex,
        )

        is_must = bool(
            item.get(
                "must_have",
                False,
            )
        )

        existing = (
            unique_requirements.get(
                canonical
            )
        )

        if (
            existing is None
            or is_must
        ):

            unique_requirements[
                canonical
            ] = {
                "skill_name": raw_name,
                "must_have": is_must,
            }

    required_names = [
        item["skill_name"]
        for item in (
            unique_requirements.values()
        )
    ]

    detected_resume_skills = set(
        extract_skills_from_text(
            resume_text,
            lexicon=lex,
            extra_skills=required_names,
        )
    )

    matched_must_have = []

    missing_must_have = []

    matched_nice_to_have = []

    missing_nice_to_have = []

    partial_skills = []

    related_matches = []

    skill_evidence = []

    required_canonicals = set()

    total_weight = 0.0

    matched_weight = 0.0

    total_must = 0

    must_score_sum = 0.0

    for canonical, item in (
        unique_requirements.items()
    ):

        raw_name = item["skill_name"]

        is_must = item["must_have"]

        required_canonicals.add(
            canonical
        )

        weight = (
            mh_w
            if is_must
            else nh_w
        )

        evidence = (
            _evaluate_requirement_skill(
                skill_name=raw_name,
                resume_text=resume_text,
                lexicon=lex,
                resume_lines=resume_lines,
                relationships=relationships,
                evidence_cache=evidence_cache,
            )
        )

        score = max(
            0.0,
            min(
                1.0,
                float(evidence["score"]),
            ),
        )

        total_weight += weight

        matched_weight += (
            weight * score
        )

        if is_must:

            total_must += 1

            must_score_sum += score

        is_matched = (
            score >= MATCH_THRESHOLD
        )

        if is_matched:

            if is_must:

                matched_must_have.append(
                    raw_name
                )

            else:

                matched_nice_to_have.append(
                    raw_name
                )

        else:

            if is_must:

                missing_must_have.append(
                    raw_name
                )

            else:

                missing_nice_to_have.append(
                    raw_name
                )

        if (
            PARTIAL_MATCH_THRESHOLD
            <= score
            < MATCH_THRESHOLD
        ):

            partial_skills.append(
                raw_name
            )

        if evidence.get(
            "match_type"
        ) == "related":

            related_matches.append(
                {
                    "required_skill": raw_name,
                    "related_skill": evidence.get(
                        "related_skill"
                    ),
                    "score": round(
                        score * 100,
                        2,
                    ),
                }
            )

        skill_evidence.append(
            {
                **evidence,
                "required_skill": raw_name,
                "must_have": is_must,
                "weight": weight,
                "score": round(score, 4),
                "score_percent": round(
                    score * 100,
                    2,
                ),
                "status": (
                    "matched"
                    if is_matched
                    else (
                        "partial"
                        if score >= (
                            PARTIAL_MATCH_THRESHOLD
                        )
                        else "missing"
                    )
                ),
            }
        )

    skill_coverage = (

        round(
            matched_weight
            / total_weight
            * 100,
            2,
        )

        if total_weight > 0

        else 100.0
    )

    must_have_coverage = (

        round(
            len(matched_must_have)
            / total_must
            * 100,
            2,
        )

        if total_must > 0

        else 100.0
    )

    weighted_must_have_coverage = (

        round(
            must_score_sum
            / total_must
            * 100,
            2,
        )

        if total_must > 0

        else 100.0
    )

    must_have_ratio = (
        f"{len(matched_must_have)}"
        f"/{total_must}"
    )

    extra_skills = sorted(
        detected_resume_skills
        - required_canonicals
    )

    return {

        # Existing response fields

        "skill_coverage": skill_coverage,

        "must_have_coverage": (
            must_have_coverage
        ),

        "must_have_ratio": (
            must_have_ratio
        ),

        "matched_skills": (
            matched_must_have
            + matched_nice_to_have
        ),

        "missing_skills": (
            missing_must_have
            + missing_nice_to_have
        ),

        "matched_must_have": (
            matched_must_have
        ),

        "missing_must_have": (
            missing_must_have
        ),

        "matched_nice_to_have": (
            matched_nice_to_have
        ),

        "missing_nice_to_have": (
            missing_nice_to_have
        ),

        "extra_skills": extra_skills,

        "has_missing_must_have": (
            len(missing_must_have) > 0
        ),

        "detected_resume_skills": sorted(
            detected_resume_skills
        ),

        # New diagnostic fields

        "weighted_must_have_coverage": (
            weighted_must_have_coverage
        ),

        "partial_skills": partial_skills,

        "related_matches": related_matches,

        "skill_evidence": skill_evidence,

        "total_required_skills": len(
            unique_requirements
        ),

        "total_detected_skills": len(
            detected_resume_skills
        ),
    }


# ============================================================
# JOB DESCRIPTION SKILL SUGGESTIONS
# ============================================================

def suggest_skills_from_jd(
    jd_text: str,
    db: Optional[Session] = None,
) -> List[Dict[str, object]]:

    lex = get_active_lexicon(db)

    detected = extract_skills_from_text(
        jd_text,
        lexicon=lex,
    )

    lines = [
        line.strip()
        for line in (
            jd_text or ""
        ).splitlines()
        if line.strip()
    ]

    must_re = re.compile(
        r"\b("
        r"must|mandatory|required|"
        r"essential|minimum|"
        r"necessary|prerequisite"
        r")\b",
        re.IGNORECASE,
    )

    optional_re = re.compile(
        r"\b("
        r"preferred|optional|"
        r"nice to have|nice-to-have|"
        r"desirable|bonus|"
        r"added advantage|"
        r"not required"
        r")\b",
        re.IGNORECASE,
    )

    suggestions = []

    for skill in detected:

        terms = _get_skill_terms(
            skill,
            lex,
        )

        is_must = False

        current_requirement_type = None

        for line in lines:

            header = line.rstrip(
                ":"
            ).strip().lower()

            if header in {
                "required skills",
                "requirements",
                "mandatory skills",
                "minimum qualifications",
                "required qualifications",
                "must have",
                "must-have skills",
            }:

                current_requirement_type = (
                    "mandatory"
                )

                continue

            if header in {
                "preferred skills",
                "preferred qualifications",
                "nice to have",
                "nice-to-have skills",
                "optional skills",
                "desirable skills",
            }:

                current_requirement_type = (
                    "optional"
                )

                continue

            if header in {
                "responsibilities",
                "job responsibilities",
                "about us",
                "benefits",
                "job description",
            }:

                current_requirement_type = None

                continue

            contains_skill = any(
                _build_term_regex(
                    term
                ).search(line)
                for term in terms
            )

            if not contains_skill:
                continue

            if optional_re.search(line):
                continue

            if must_re.search(line):

                is_must = True

                break

            if (
                current_requirement_type
                == "mandatory"
            ):

                is_must = True

                break

        suggestions.append(
            {
                "skill_name": skill,
                "must_have": is_must,
            }
        )

    return suggestions
