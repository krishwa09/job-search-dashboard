"""Extract plain text from uploaded resume files (PDF / DOCX / TXT)."""
from __future__ import annotations

import io
import re
import zipfile


class UnsupportedDocument(Exception):
    pass


def _clean(text: str) -> str:
    text = text.replace("\xa0", " ").replace("\u2022", "\n• ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _from_pdf(data: bytes) -> str:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    pages = []
    for page in reader.pages:
        try:
            pages.append(page.extract_text() or "")
        except Exception:  # pragma: no cover - malformed page
            pages.append("")
    return "\n".join(pages)


def _from_docx(data: bytes) -> str:
    import docx  # python-docx

    document = docx.Document(io.BytesIO(data))
    parts: list[str] = []
    for para in document.paragraphs:
        if para.text.strip():
            parts.append(para.text)
    for table in document.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells if c.text.strip()]
            if cells:
                parts.append("  ".join(cells))
    return "\n".join(parts)


def extract_text(filename: str, content_type: str, data: bytes) -> str:
    name = (filename or "").lower()
    ctype = (content_type or "").lower()

    if name.endswith(".pdf") or "pdf" in ctype:
        text = _from_pdf(data)
    elif name.endswith((".docx", ".dotx")) or "wordprocessingml" in ctype:
        text = _from_docx(data)
    elif name.endswith(".txt") or ctype.startswith("text/"):
        text = data.decode("utf-8", errors="replace")
    elif name.endswith(".doc"):
        raise UnsupportedDocument(
            "Legacy .doc files are not supported. Please save as .docx or PDF and upload again."
        )
    else:
        # last resort: sniff
        if data[:4] == b"%PDF":
            text = _from_pdf(data)
        elif data[:2] == b"PK" and zipfile.is_zipfile(io.BytesIO(data)):
            text = _from_docx(data)
        else:
            raise UnsupportedDocument(
                "Unsupported file type. Upload a PDF or DOCX resume."
            )

    text = _clean(text)
    if len(text) < 80:
        raise UnsupportedDocument(
            "Could not read any text from this file. If it is a scanned image PDF, "
            "upload a text-based PDF or a DOCX instead."
        )
    return text
