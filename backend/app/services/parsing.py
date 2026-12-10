import io
import zipfile
from dataclasses import dataclass, field
from typing import Any, List

from fastapi import HTTPException, UploadFile

MAX_FILE_BYTES = 5 * 1024 * 1024
LOW_TEXT_CHAR_THRESHOLD = 40


@dataclass
class ParsedResume:
    file_type: str
    content: bytes
    text: str
    text_quality: str  # "ok" or "low"
    hidden_text_findings: List[str] = field(default_factory=list)


def validate_upload(file: UploadFile, consent: bool) -> tuple[str, bytes]:
    """Validate consent, size (<= 5 MB), filename extension, and magic bytes."""
    if not consent:
        raise HTTPException(status_code=400, detail="Consent is required")
    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename is required")

    content = file.file.read()
    file.file.seek(0)
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="Empty file")
    if len(content) > MAX_FILE_BYTES:
        raise HTTPException(status_code=400, detail="File too large (max 5 MB)")

    header = content[:4]
    ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if header.startswith(b"%PDF"):
        if ext and ext != "pdf":
            raise HTTPException(status_code=400, detail="File extension does not match PDF content")
        file_type = "pdf"
    elif header.startswith(b"PK\x03\x04"):
        if ext and ext != "docx":
            raise HTTPException(status_code=400, detail="File extension does not match DOCX content")
        file_type = "docx"
    else:
        raise HTTPException(status_code=400, detail="Unsupported file type; only PDF or DOCX allowed")

    return file_type, content


def _is_white_color(color: Any) -> bool:
    if color is None:
        return False
    if isinstance(color, (int, float)):
        return float(color) >= 0.95
    if isinstance(color, (list, tuple)) and len(color) in (3, 4):
        return all(float(c) >= 0.95 for c in color[:3])
    return False


def _extract_pdf(content: bytes) -> tuple[str, List[str]]:
    import pdfplumber

    findings: List[str] = []
    pages_text: List[str] = []
    try:
        with pdfplumber.open(io.BytesIO(content)) as pdf:
            if len(pdf.pages) == 0:
                raise HTTPException(status_code=400, detail="PDF contains no readable pages")
            for page_idx, page in enumerate(pdf.pages, start=1):
                pages_text.append(page.extract_text() or "")
                white_chars = 0
                tiny_chars = 0
                offpage_chars = 0
                for ch in getattr(page, "chars", []) or []:
                    if _is_white_color(ch.get("non_stroking_color")):
                        white_chars += 1
                    size = ch.get("size")
                    if size is not None and float(size) < 2.0:
                        tiny_chars += 1
                    x0 = ch.get("x0", 0)
                    top = ch.get("top", 0)
                    if x0 < -5 or top < -5 or x0 > (page.width + 5):
                        offpage_chars += 1
                if white_chars >= 10:
                    findings.append(f"Page {page_idx}: {white_chars} white-colored characters detected")
                if tiny_chars >= 10:
                    findings.append(f"Page {page_idx}: {tiny_chars} microscopic (<2pt) characters detected")
                if offpage_chars >= 10:
                    findings.append(f"Page {page_idx}: {offpage_chars} off-page characters detected")
        return "\n".join(pages_text), findings
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Corrupt or unreadable PDF file: {exc}")


def _extract_docx(content: bytes) -> tuple[str, List[str]]:
    from docx import Document
    from docx.oxml.ns import qn

    findings: List[str] = []
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as zf:
            if "word/document.xml" not in zf.namelist():
                raise HTTPException(status_code=400, detail="Invalid DOCX archive (missing document.xml)")
        doc = Document(io.BytesIO(content))
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Corrupt or unreadable DOCX file: {exc}")

    paragraphs: List[str] = []
    white_runs = 0
    vanished_runs = 0
    tiny_runs = 0

    for p in doc.paragraphs:
        paragraphs.append(p.text)
        for run in p.runs:
            txt = (run.text or "").strip()
            if not txt:
                continue
            if run.font.color and run.font.color.rgb and str(run.font.color.rgb).upper() == "FFFFFF":
                white_runs += 1
            if run.font.size and run.font.size.pt < 2.0:
                tiny_runs += 1
            rPr = run._r.find(qn("w:rPr"))
            if rPr is not None and rPr.find(qn("w:vanish")) is not None:
                vanished_runs += 1

    if white_runs > 0:
        findings.append(f"DOCX contains {white_runs} white-colored text run(s)")
    if vanished_runs > 0:
        findings.append(f"DOCX contains {vanished_runs} hidden (vanish) text run(s)")
    if tiny_runs > 0:
        findings.append(f"DOCX contains {tiny_runs} microscopic (<2pt) text run(s)")

    return "\n".join(paragraphs), findings


def parse_resume_upload(file: UploadFile, consent: bool) -> ParsedResume:
    """Validate and extract text + hidden-text signals from an uploaded PDF or DOCX."""
    file_type, content = validate_upload(file, consent)
    if file_type == "pdf":
        text, hidden = _extract_pdf(content)
    else:
        text, hidden = _extract_docx(content)

    clean_len = len(text.strip())
    text_quality = "ok" if clean_len >= LOW_TEXT_CHAR_THRESHOLD else "low"
    return ParsedResume(
        file_type=file_type,
        content=content,
        text=text,
        text_quality=text_quality,
        hidden_text_findings=hidden,
    )
