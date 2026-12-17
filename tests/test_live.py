"""Opt-in end-to-end smoke test against the real LLM.

Run with: uv run pytest -m live   (needs ANTHROPIC_API_KEY; costs a few LLM calls)
"""

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from jd_match import api  # imports jd_match.llm, which loads .env
from jd_match.schemas import AnalysisResult

PAIR = Path(__file__).parent / "fixtures" / "pairs" / "backend"

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(not os.environ.get("ANTHROPIC_API_KEY"), reason="ANTHROPIC_API_KEY not set"),
]


def test_analyze_fixture_pair_live(monkeypatch):
    # Spy on (not replace) JD parsing so we can check missing skills against what the LLM parsed.
    parsed = []
    parse_jd = api.parse_jd

    def spy_parse_jd(text):
        parsed.append(parse_jd(text))
        return parsed[-1]

    monkeypatch.setattr(api, "parse_jd", spy_parse_jd)

    response = TestClient(api.app).post(
        "/analyze",
        json={"cv_text": (PAIR / "cv.txt").read_text(), "jd_text": (PAIR / "jd.txt").read_text()},
    )

    assert response.status_code == 200, response.text
    result = AnalysisResult.model_validate(response.json())
    assert 0 <= result.score <= 100
    assert set(result.missing_skills) <= set(parsed[0].required_skills)
