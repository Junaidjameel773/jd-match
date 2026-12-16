from typing import Annotated

from fastapi import FastAPI
from pydantic import BaseModel, StringConstraints

from jd_match import __version__
from jd_match.parse import parse_cv, parse_jd
from jd_match.schemas import AnalysisResult
from jd_match.score import score

MAX_TEXT_CHARS = 50_000

app = FastAPI(title="jd-match", version=__version__)

InputText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_TEXT_CHARS)
]


class AnalyzeRequest(BaseModel):
    cv_text: InputText
    jd_text: InputText
    rewrites: bool = True


def analyze(cv_text: str, jd_text: str, rewrites: bool = True) -> AnalysisResult:
    """Parse both texts, score the match, and (later) suggest bullet rewrites."""
    value, matched, missing = score(parse_cv(cv_text), parse_jd(jd_text))
    # ponytail: rewrites stay empty until the bullet-rewrite feature (#9) lands.
    return AnalysisResult(score=value, matched_skills=matched, missing_skills=missing)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "version": __version__}


@app.post("/analyze")
def analyze_text(request: AnalyzeRequest) -> AnalysisResult:
    """Analyze a CV against a job description, both supplied as plain text."""
    return analyze(request.cv_text, request.jd_text, request.rewrites)
