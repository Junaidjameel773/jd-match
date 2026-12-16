"""End to end: extract -> parse (LLM replaced by recorded JSON outputs) -> score."""

from pathlib import Path

import pytest

from jd_match import parse
from jd_match.extract import extract_text
from jd_match.schemas import CV, JobDescription
from jd_match.score import score

PAIRS = Path(__file__).parent / "fixtures" / "pairs"


def run_pair(name: str, monkeypatch: pytest.MonkeyPatch) -> tuple[int, list[str], list[str]]:
    pair = PAIRS / name
    recorded = {
        CV: CV.model_validate_json((pair / "cv.json").read_text()),
        JobDescription: JobDescription.model_validate_json((pair / "jd.json").read_text()),
    }
    cv_text = extract_text("cv.txt", (pair / "cv.txt").read_bytes())
    jd_text = extract_text("jd.txt", (pair / "jd.txt").read_bytes())

    def fake_structured(prompt, model_cls):
        # The extracted text must reach the LLM prompt unchanged.
        assert (cv_text if model_cls is CV else jd_text) in prompt
        return recorded[model_cls]

    monkeypatch.setattr(parse, "structured", fake_structured)
    return score(parse.parse_cv(cv_text), parse.parse_jd(jd_text))


def test_good_fit_pair(monkeypatch) -> None:
    value, matched, missing = run_pair("backend", monkeypatch)
    # 5/5 required, 1/2 nice-to-have: 0.8 * 1.0 + 0.2 * 0.5 = 0.9
    assert value == 90
    assert matched == ["python", "postgresql", "docker", "aws", "rest api", "redis"]
    assert missing == []


def test_poor_fit_pair(monkeypatch) -> None:
    value, matched, missing = run_pair("analyst_ml", monkeypatch)
    # 1/5 required, 1/2 nice-to-have: 0.8 * 0.2 + 0.2 * 0.5 = 0.26
    assert value == 26
    assert matched == ["python", "sql"]
    assert missing == ["pytorch", "machine learning", "kubernetes", "spark"]


@pytest.mark.parametrize("name", ["backend", "analyst_ml"])
def test_recorded_skills_appear_in_source_text(name: str) -> None:
    # Recorded outputs must follow the parse prompt's rule: never invent skills.
    pair = PAIRS / name
    cv = CV.model_validate_json((pair / "cv.json").read_text())
    jd = JobDescription.model_validate_json((pair / "jd.json").read_text())
    cv_text = (pair / "cv.txt").read_text().casefold()
    jd_text = (pair / "jd.txt").read_text().casefold()
    assert [s for s in cv.skills if s not in cv_text] == []
    assert [s for s in jd.required_skills + jd.nice_to_have_skills if s not in jd_text] == []


def test_good_fit_scores_higher(monkeypatch) -> None:
    assert run_pair("backend", monkeypatch)[0] > run_pair("analyst_ml", monkeypatch)[0]
