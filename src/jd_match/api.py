import logging
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, Form, HTTPException, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, StringConstraints, ValidationError

from jd_match import __version__
from jd_match.extract import SUPPORTED_EXTENSIONS, extract_text
from jd_match.llm import LLMError
from jd_match.parse import parse_cv, parse_jd
from jd_match.rewrite import suggest_rewrites
from jd_match.schemas import AnalysisResult
from jd_match.score import score

MAX_TEXT_CHARS = 50_000
MAX_UPLOAD_BYTES = 5 * 1024 * 1024

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

app = FastAPI(title="jd-match", version=__version__)


@app.exception_handler(LLMError)
def llm_error(request: Request, exc: LLMError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": str(exc)})


InputText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_TEXT_CHARS)
]


class AnalyzeRequest(BaseModel):
    cv_text: InputText
    jd_text: InputText
    rewrites: bool = True


def analyze(cv_text: str, jd_text: str, rewrites: bool = True) -> AnalysisResult:
    """Parse both texts, score the match, and optionally suggest bullet rewrites."""
    cv, jd = parse_cv(cv_text), parse_jd(jd_text)
    value, matched, missing = score(cv, jd)
    return AnalysisResult(
        score=value,
        matched_skills=matched,
        missing_skills=missing,
        rewrites=suggest_rewrites(cv, jd) if rewrites else [],
    )


def _read_upload(upload: UploadFile) -> str:
    """Return the text of an uploaded file; 415 for unsupported types, 413 for big files."""
    name = upload.filename or ""
    ext = Path(name).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            415,
            f"Unsupported file type {ext or '(none)'} for {name!r}; "
            f"use {', '.join(SUPPORTED_EXTENSIONS)}",
        )
    data = upload.file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, f"{name} is larger than {MAX_UPLOAD_BYTES // 1024 // 1024} MB")
    try:
        return extract_text(name, data)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "version": __version__}


@app.post("/analyze")
def analyze_text(request: AnalyzeRequest) -> AnalysisResult:
    """Analyze a CV against a job description, both supplied as plain text."""
    return analyze(request.cv_text, request.jd_text, request.rewrites)


@app.post("/analyze/upload")
def analyze_upload(
    cv_file: UploadFile,
    jd_file: UploadFile | None = None,
    jd_text: Annotated[str | None, Form()] = None,
    rewrites: Annotated[bool, Form()] = True,
) -> AnalysisResult:
    """Analyze an uploaded CV file against a JD sent as a file (`jd_file`) or text (`jd_text`)."""
    if (jd_file is None) == (jd_text is None):
        raise HTTPException(422, "Send exactly one of jd_file or jd_text")
    try:
        request = AnalyzeRequest(
            cv_text=_read_upload(cv_file),
            jd_text=jd_text if jd_file is None else _read_upload(jd_file),
            rewrites=rewrites,
        )
    except ValidationError as e:
        # Same 422 shape as /analyze, e.g. for a blank or over-long extracted text.
        raise RequestValidationError(e.errors(include_url=False)) from e
    return analyze(request.cv_text, request.jd_text, request.rewrites)
