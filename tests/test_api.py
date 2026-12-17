from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from jd_match import __version__, api, parse, rewrite
from jd_match.api import MAX_TEXT_CHARS, MAX_UPLOAD_BYTES, app
from jd_match.rewrite import RewriteSuggestions
from jd_match.schemas import CV, Experience, JobDescription, Rewrite

FIXTURES = Path(__file__).parent / "fixtures"

client = TestClient(app)


@pytest.fixture
def fake_llm(monkeypatch):
    """Replace the LLM steps with canned results; record the texts that reached the parser."""
    seen = []

    def fake_cv(text):
        seen.append(text)
        return CV(skills=["python", "sql"])

    def fake_jd(text):
        seen.append(text)
        return JobDescription(title="Dev", required_skills=["python", "go"])

    monkeypatch.setattr(api, "parse_cv", fake_cv)
    monkeypatch.setattr(api, "parse_jd", fake_jd)
    monkeypatch.setattr(api, "suggest_rewrites", lambda cv, jd: [])
    return seen


CV_BULLET = "Wrote Python services backed by PostgreSQL"
LLM_REPLIES = {
    CV: CV(
        skills=["python", "postgresql"],
        experience=[Experience(title="Dev", company="Acme", bullets=[CV_BULLET])],
    ),
    JobDescription: JobDescription(title="Backend", required_skills=["python", "go"]),
    RewriteSuggestions: RewriteSuggestions(
        rewrites=[
            Rewrite(original=CV_BULLET, suggested="Built Python backend APIs", reason="JD words"),
            Rewrite(original="Not in the CV", suggested="x", reason="y"),
        ]
    ),
}


@pytest.fixture
def fake_structured(monkeypatch):
    """Patch only the LLM call, so the real parse, score, and rewrite code runs.

    Returns the list of requested output types, one per LLM call.
    """
    calls = []

    def structured(prompt, model_cls):
        calls.append(model_cls)
        return LLM_REPLIES[model_cls]

    monkeypatch.setattr(parse, "structured", structured)
    monkeypatch.setattr(rewrite, "structured", structured)
    return calls


EXPECTED = {
    "score": 60,
    "matched_skills": ["python"],
    "missing_skills": ["go"],
    "rewrites": [
        {"original": CV_BULLET, "suggested": "Built Python backend APIs", "reason": "JD words"}
    ],
}


def test_analyze_full_pipeline(fake_structured) -> None:
    response = client.post("/analyze", json={"cv_text": "my cv", "jd_text": "the job"})
    assert response.status_code == 200
    assert response.json() == EXPECTED
    assert fake_structured == [CV, JobDescription, RewriteSuggestions]


@pytest.mark.parametrize("name", ["sample.txt", "sample.pdf"])
def test_upload_full_pipeline(fake_structured, name) -> None:
    files = {"cv_file": (name, (FIXTURES / name).read_bytes()), "jd_file": ("jd.txt", b"job")}
    response = upload(files)
    assert response.status_code == 200
    assert response.json() == EXPECTED
    assert fake_structured == [CV, JobDescription, RewriteSuggestions]


def test_analyze_rewrites_false_skips_rewrite_call(fake_structured) -> None:
    body = {"cv_text": "my cv", "jd_text": "the job", "rewrites": False}
    response = client.post("/analyze", json=body)
    assert response.status_code == 200
    assert response.json() == {**EXPECTED, "rewrites": []}
    assert fake_structured == [CV, JobDescription]


def test_upload_rewrites_false_skips_rewrite_call(fake_structured) -> None:
    response = upload({"cv_file": ("cv.txt", b"my cv")}, {"jd_text": "job", "rewrites": "false"})
    assert response.status_code == 200
    assert response.json()["rewrites"] == []
    assert fake_structured == [CV, JobDescription]


def test_health() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": __version__}


def test_analyze(fake_llm) -> None:
    response = client.post("/analyze", json={"cv_text": "my cv", "jd_text": "the job"})
    assert response.status_code == 200
    assert response.json() == {
        "score": 60,
        "matched_skills": ["python"],
        "missing_skills": ["go"],
        "rewrites": [],
    }
    assert fake_llm == ["my cv", "the job"]


@pytest.mark.parametrize("field", ["cv_text", "jd_text"])
@pytest.mark.parametrize("value", ["", "   \n\t"])
def test_analyze_rejects_blank_text(fake_llm, field, value) -> None:
    body = {"cv_text": "my cv", "jd_text": "the job", field: value}
    response = client.post("/analyze", json=body)
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", field]
    assert fake_llm == []


def test_analyze_rejects_too_long_text(fake_llm) -> None:
    body = {"cv_text": "x" * (MAX_TEXT_CHARS + 1), "jd_text": "the job"}
    response = client.post("/analyze", json=body)
    assert response.status_code == 422
    assert f"at most {MAX_TEXT_CHARS} characters" in response.json()["detail"][0]["msg"]
    assert fake_llm == []


def test_analyze_accepts_text_at_the_limit_after_trimming(fake_llm) -> None:
    text = "x" * MAX_TEXT_CHARS
    response = client.post("/analyze", json={"cv_text": f"  {text}\n", "jd_text": "the job"})
    assert response.status_code == 200
    assert fake_llm[0] == text


def test_analyze_is_in_openapi_schema() -> None:
    op = client.get("/openapi.json").json()["paths"]["/analyze"]["post"]
    ok = op["responses"]["200"]["content"]["application/json"]["schema"]
    assert ok == {"$ref": "#/components/schemas/AnalysisResult"}


def upload(files: dict, data: dict | None = None):
    return client.post("/analyze/upload", files=files, data=data or {})


@pytest.mark.parametrize("name", ["sample.pdf", "sample.docx", "sample.txt"])
def test_upload_with_jd_file(fake_llm, name) -> None:
    files = {"cv_file": (name, (FIXTURES / name).read_bytes()), "jd_file": ("jd.md", b"the job")}
    response = upload(files)
    assert response.status_code == 200
    assert response.json()["score"] == 60
    assert "Python developer with PostgreSQL experience" in fake_llm[0]
    assert fake_llm[1] == "the job"


def test_upload_with_jd_text(fake_llm) -> None:
    response = upload({"cv_file": ("cv.txt", b"my cv")}, {"jd_text": "the job"})
    assert response.status_code == 200
    assert fake_llm == ["my cv", "the job"]


@pytest.mark.parametrize("both", [False, True])
def test_upload_needs_exactly_one_jd(fake_llm, both) -> None:
    files = {"cv_file": ("cv.txt", b"my cv")}
    data = {}
    if both:
        files["jd_file"] = ("jd.txt", b"the job")
        data["jd_text"] = "the job"
    response = upload(files, data)
    assert response.status_code == 422
    assert "exactly one of jd_file or jd_text" in response.json()["detail"]
    assert fake_llm == []


def test_upload_too_large(fake_llm) -> None:
    response = upload({"cv_file": ("cv.txt", b"x" * (MAX_UPLOAD_BYTES + 1))}, {"jd_text": "job"})
    assert response.status_code == 413
    assert "larger than 5 MB" in response.json()["detail"]
    assert fake_llm == []


@pytest.mark.parametrize(
    ("name", "message"),
    [("cv.rtf", "Unsupported file type .rtf for 'cv.rtf'"), ("cv", "type (none) for 'cv'")],
)
def test_upload_unsupported_type(fake_llm, name, message) -> None:
    response = upload({"cv_file": (name, b"data")}, {"jd_text": "job"})
    assert response.status_code == 415
    assert message in response.json()["detail"]
    assert fake_llm == []


def test_upload_extension_is_case_insensitive(fake_llm) -> None:
    response = upload({"cv_file": ("CV.TXT", b"my cv")}, {"jd_text": "job"})
    assert response.status_code == 200
    assert fake_llm == ["my cv", "job"]


def test_upload_corrupt_file(fake_llm) -> None:
    response = upload({"cv_file": ("cv.pdf", b"not a pdf")}, {"jd_text": "job"})
    assert response.status_code == 422
    assert "not a valid .pdf" in response.json()["detail"]
    assert fake_llm == []


def test_upload_blank_extracted_text(fake_llm) -> None:
    response = upload({"cv_file": ("cv.txt", b"  \n ")}, {"jd_text": "job"})
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["cv_text"]
    assert fake_llm == []
