"""Extract plain text from uploaded CV / job-description files."""

import io
import re
from pathlib import Path

from docx import Document
from pypdf import PdfReader


def extract_text(filename: str, data: bytes) -> str:
    """Return the text of a PDF, DOCX, TXT, or MD file with whitespace collapsed."""
    ext = Path(filename).suffix.lower()
    if ext == ".pdf":
        text = "\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(data)).pages)
    elif ext == ".docx":
        text = "\n".join(p.text for p in Document(io.BytesIO(data)).paragraphs)
    elif ext in (".txt", ".md"):
        text = data.decode("utf-8", errors="replace")
    else:
        raise ValueError(f"Unsupported file type: {ext or '(none)'}; use .pdf, .docx, .txt or .md")
    # Collapse runs of spaces/tabs, then runs of blank lines.
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    text = re.sub(r"\s*\n\s*", "\n", text)
    return text.strip()
