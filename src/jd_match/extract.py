"""Extract plain text from uploaded CV / job-description files."""

import io
import re
from pathlib import Path
from zipfile import BadZipFile

from docx import Document
from pypdf import PdfReader
from pypdf.errors import PyPdfError

SUPPORTED_EXTENSIONS = (".pdf", ".docx", ".txt", ".md")


def _read(ext: str, data: bytes) -> str:
    if ext == ".pdf":
        return "\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(data)).pages)
    if ext == ".docx":
        return "\n".join(p.text for p in Document(io.BytesIO(data)).paragraphs)
    if ext in (".txt", ".md"):
        return data.decode("utf-8", errors="replace")
    raise ValueError(
        f"Unsupported file type: {ext or '(none)'}; use {', '.join(SUPPORTED_EXTENSIONS)}"
    )


def extract_text(filename: str, data: bytes) -> str:
    """Return the text of a PDF, DOCX, TXT, or MD file with whitespace collapsed.

    Raises ValueError for unsupported extensions and for corrupt or mislabeled files.
    """
    ext = Path(filename).suffix.lower()
    try:
        text = _read(ext, data)
    except (PyPdfError, BadZipFile, KeyError) as e:
        raise ValueError(f"Could not read {filename}: not a valid {ext} file") from e
    # Collapse runs of spaces/tabs, then runs of blank lines.
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    text = re.sub(r"\s*\n\s*", "\n", text)
    return text.strip()
