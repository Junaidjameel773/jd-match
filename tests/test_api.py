import pytest
from fastapi.testclient import TestClient

from jd_match import __version__, api
from jd_match.api import MAX_TEXT_CHARS, app
from jd_match.schemas import CV, JobDescription

client = TestClient(app)


@pytest.fixture
def fake_llm(monkeypatch):
    """Replace parsing with canned results; record the texts that reached the parser."""
    seen = []

    def fake_cv(text):
        seen.append(text)
        return CV(skills=["python", "sql"])

    def fake_jd(text):
        seen.append(text)
        return JobDescription(title="Dev", required_skills=["python", "go"])

    monkeypatch.setattr(api, "parse_cv", fake_cv)
    monkeypatch.setattr(api, "parse_jd", fake_jd)
    return seen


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
