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
ADDRESS_LINE_RE = re.compile(
    r"(?im)^[ \t]*(?:address|residential address|permanent address|location)\s*:\s*[^\n]+$"
)
STREET_ADDRESS_RE = re.compile(
    r"\b\d{1,5}[A-Za-z]?\s+[A-Za-z0-9.\s]{2,40}\b(?:Street|St|Road|Rd|Avenue|Ave|Lane|Ln|Boulevard|Blvd|Nagar|Colony|Sector|Layout|Cross|Main)\b\.?",
    re.IGNORECASE,
)
PIN_ZIP_RE = re.compile(r"\b(?:\d{6}|\d{5}(?:-\d{4})?)\b")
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


def _mask_names(text: str, resume_name: str, account_name: str) -> str:
    """Mask personal names from explicit Name: lines and provided hints."""
    names = set()
    if resume_name:
        names.add(resume_name.strip())
    if account_name and "@" not in account_name:
        names.add(account_name.strip())

    # Extract name from explicit "Name: ..." header if present
    for m in LABELED_NAME_RE.finditer(text):
        candidate_name = m.group(2).strip()
        if candidate_name:
            names.add(candidate_name)

    for n in list(names):
        for part in n.split():
            if len(part) > 1:
                names.add(part)

    for name in sorted(names, key=len, reverse=True):
        escaped = re.escape(name)
        text = re.sub(rf"\b{escaped}\b", "[NAME]", text, flags=re.IGNORECASE)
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

    # 3. Mask names
    masked = _mask_names(masked, resume_name, account_name)

    # 4. Mask DOB (before phone/PIN so numbers inside dates aren't partially eaten)
    masked = DOB_LABELED_RE.sub("[DOB]", masked)
    masked = DOB_DATE_RE.sub("[DOB]", masked)

    # 5. Mask phones (+91, international, 10-digit)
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
