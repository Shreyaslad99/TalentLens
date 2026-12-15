import re
from typing import Tuple

# Compiled patterns (single backslashes inside raw strings)
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
LINKEDIN_RE = re.compile(r"https?://(?:www\.)?linkedin\.com/[^\s,;)\]]+", re.IGNORECASE)
GITHUB_RE = re.compile(r"https?://(?:www\.)?github\.com/[^\s,;)\]]+", re.IGNORECASE)
URL_RE = re.compile(r"(?:https?://|www\.)[^\s,;)\]]+", re.IGNORECASE)
PHONE_RE = re.compile(
    r"(?:\+91[\s.-]?\d{10}|\+\d{1,3}[\s.-]?\(?\d{2,4}\)?[\s.-]?\d{3,5}[\s.-]?\d{4}|\b(?:\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}|\d{10})\b)"
)
INDIAN_MOBILE_RE = re.compile(
    r"(?<!\w)(?:\+91[ .-]*)?[6-9]\d{4}[ .-]\d{5}(?!\w)"
)

BARE_PROFILE_RE = re.compile(
    r"(?i)\b(?:linkedin\.com/in|github\.com)/[^\s,;)\]]+"
)

ADDRESS_LINE_RE = re.compile(
    r"(?im)^[ \t]*(?:address|residential address|permanent address|location)\s*:\s*[^\n]+$"
)
STREET_ADDRESS_RE = re.compile(
    r"\b\d{1,5}[A-Za-z]?\s+[A-Za-z0-9.\s]{2,40}\b(?:Street|St|Road|Rd|Avenue|Ave|Lane|Ln|Boulevard|Blvd|Nagar|Colony|Sector|Layout|Cross|Main)\b\.?",
    re.IGNORECASE,
)
PIN_ZIP_RE = re.compile(
    r"(?i)\b(?:PIN(?:\s*CODE)?|ZIP(?:\s*CODE)?|POSTAL\s*CODE)"
    r"\s*[:\-]?\s*(?:\d{6}|\d{5}(?:-\d{4})?)\b"
)
DOB_LABELED_RE = re.compile(
    r"\b(?:DOB|Date of Birth|Birth\s*Date)\s*[:\-]?\s*(?:\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|\d{4}[/-]\d{1,2}[/-]\d{1,2}|[A-Za-z]{3,9}\s+\d{1,2},?\s+\d{4})\b",
    re.IGNORECASE,
)
DOB_DATE_RE = re.compile(
    r"\b(?:\d{1,2}[/-]\d{1,2}[/-](?:19|20)\d{2}|(?:19|20)\d{2}[/-]\d{1,2}[/-]\d{1,2})\b"
)
AGE_RE = re.compile(r"\bAge\s*[:\-]?\s*\d{1,3}\b(?:\s*(?:yrs?|years?))?", re.IGNORECASE)
LABELED_PERSONAL_RE = {
    re.compile(r"\bGender\s*[:\-]?\s*[A-Za-z-]+", re.IGNORECASE): "[GENDER]",
    re.compile(r"\bNationality\s*[:\-]?\s*[A-Za-z-]+", re.IGNORECASE): "[NATIONALITY]",
    re.compile(r"\bReligion\s*[:\-]?\s*[A-Za-z-]+", re.IGNORECASE): "[RELIGION]",
    re.compile(r"\bMarital\s+Status\s*[:\-]?\s*[A-Za-z-]+", re.IGNORECASE): "[MARITAL_STATUS]",
}
LABELED_NAME_RE = re.compile(r"(?im)^([ \t]*Name\s*[:\-]\s*)([A-Za-z][A-Za-z \t.'-]{1,60})$")


def _mask_names(
    text: str,
    resume_name: str,
    account_name: str,
) -> str:
    """Mask explicit names and conservative resume-header names."""

    names = set()

    if resume_name and resume_name.strip():
        names.add(resume_name.strip())

    if account_name and "@" not in account_name:
        if account_name.strip():
            names.add(account_name.strip())

    for match in LABELED_NAME_RE.finditer(text):
        candidate = match.group(2).strip()

        if candidate:
            names.add(candidate)

    lines = [
        line.strip()
        for line in text.splitlines()
        if line.strip()
    ]

    excluded_words = {
        "resume", "curriculum", "vitae", "profile",
        "summary", "experience", "education", "skills",
        "developer", "engineer", "manager", "analyst",
        "consultant", "student", "designer", "architect",
        "software", "data", "science", "scientist",
        "python", "java", "javascript", "cloud",
        "full", "stack", "frontend", "backend",
        "machine", "learning", "artificial", "intelligence",
        "project", "projects", "professional", "objective",
        "technical", "senior", "junior", "intern",
        "research", "associate", "specialist",
        "contact", "details", "information", "devops",
        "business", "administration", "web", "mobile",
    }

    if lines:

        header = lines[0]
        parts = header.split()

        has_contact_context = any(
            token in line
            for line in lines[1:5]
            for token in (
                "[EMAIL]",
                "[PHONE]",
                "[URL]",
                "[LINKEDIN]",
                "[GITHUB]",
            )
        ) or any(
            PHONE_RE.search(line)
            or INDIAN_MOBILE_RE.search(line)
            for line in lines[1:5]
        )

        if (
            has_contact_context
            and 2 <= len(parts) <= 4
            and len(header) <= 60
            and re.fullmatch(
                r"[^\W\d_]+(?:[ .'-]+[^\W\d_]+)+",
                header,
                flags=re.UNICODE,
            )
            and all(
                word[0].isupper()
                for word in parts
            )
            and not any(
                word.lower() in excluded_words
                for word in parts
            )
        ):
            names.add(header)

    # Mask full names without removing unrelated skill words.

    for name in sorted(names, key=len, reverse=True):

        text = re.sub(
            rf"(?<!\w){re.escape(name)}(?!\w)",
            "[NAME]",
            text,
            flags=re.IGNORECASE,
        )

    return text


def mask_personal_data(
    original_text: str,
    resume_name: str = "",
    account_name: str = "",
) -> Tuple[str, str]:
    """Return (original_text, masked_text) with personal identifiers redacted before scoring."""
    if not original_text:
        return original_text, ""

    masked = original_text

    # 1. Mask emails first so account/name masking cannot corrupt email text
    masked = EMAIL_RE.sub("[EMAIL]", masked)

    # 2. Mask specific links before generic URLs
    masked = LINKEDIN_RE.sub("[LINKEDIN]", masked)
    masked = GITHUB_RE.sub("[GITHUB]", masked)
    masked = URL_RE.sub("[URL]", masked)
    masked = BARE_PROFILE_RE.sub("[URL]", masked)

    # 3. Mask names
    masked = _mask_names(masked, resume_name, account_name)

    # 4. Mask DOB (before phone/PIN so numbers inside dates aren't partially eaten)
    masked = DOB_LABELED_RE.sub("[DOB]", masked)
    # Unlabelled dates are preserved as potential work evidence.

    # 5. Mask phones (+91, international, 10-digit)
    masked = INDIAN_MOBILE_RE.sub("[PHONE]", masked)
    masked = PHONE_RE.sub("[PHONE]", masked)

    # 6. Mask labeled addresses, street addresses, and PIN/ZIP codes
    masked = ADDRESS_LINE_RE.sub("[ADDRESS]", masked)
    masked = STREET_ADDRESS_RE.sub("[ADDRESS]", masked)
    masked = PIN_ZIP_RE.sub("[ZIP]", masked)

    # 7. Mask age, gender, nationality, religion, marital status
    masked = AGE_RE.sub("[AGE]", masked)
    for pattern, token in LABELED_PERSONAL_RE.items():
        masked = pattern.sub(token, masked)

    return original_text, masked
