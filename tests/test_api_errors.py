"""LLM failures through the API: real structured() with a fake Anthropic client."""

import logging
from types import SimpleNamespace

import anthropic
import httpx2
import pytest
from fastapi.testclient import TestClient

from jd_match import llm
from jd_match.api import app
from jd_match.rewrite import RewriteSuggestions
from jd_match.schemas import CV, Experience, JobDescription

client = TestClient(app)
REQUEST = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")
CV_TEXT = "Secret Candidate, wrote Python services"
JD_TEXT = "Confidential Corp needs a Go engineer"
REPLIES = {
    CV: CV(
        skills=["python"],
        experience=[Experience(title="Dev", company="Acme", bullets=["Wrote Python services"])],
    ),
    JobDescription: JobDescription(title="Engineer", required_skills=["go"]),
    RewriteSuggestions: RewriteSuggestions(),
}


@pytest.fixture
def provider(monkeypatch):
    """Fake Anthropic client; set `provider.error` to make every call raise it."""
    state = SimpleNamespace(error=None)

    class FakeClient:
        def __init__(self, **kwargs) -> None:
            self.messages = self

        def parse(self, output_format, **kwargs):
            if state.error is not None:
                raise state.error
            return SimpleNamespace(parsed_output=REPLIES[output_format], stop_reason="end_turn")

    monkeypatch.setattr(llm.anthropic, "Anthropic", FakeClient)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    return state


def analyze():
    return client.post("/analyze", json={"cv_text": CV_TEXT, "jd_text": JD_TEXT})


@pytest.mark.parametrize(
    ("error", "status", "detail"),
    [
        (anthropic.APITimeoutError(request=REQUEST), 504, "LLM request timed out; try again"),
        (
            anthropic.RateLimitError(
                "slow down", response=httpx2.Response(429, request=REQUEST), body=None
            ),
            503,
            "LLM provider is rate limiting or overloaded; try again later",
        ),
    ],
)
def test_provider_error_status(provider, error, status, detail) -> None:
    provider.error = error
    response = analyze()
    assert response.status_code == status
    assert response.json() == {"detail": detail}


def test_missing_api_key_is_503(provider, monkeypatch) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    response = analyze()
    assert response.status_code == 503
    assert "ANTHROPIC_API_KEY is not set" in response.json()["detail"]


def test_upload_maps_llm_errors_too(provider) -> None:
    provider.error = anthropic.APITimeoutError(request=REQUEST)
    response = client.post(
        "/analyze/upload", files={"cv_file": ("cv.txt", CV_TEXT.encode())}, data={"jd_text": "job"}
    )
    assert response.status_code == 504


@pytest.mark.parametrize("fail", [False, True])
def test_logs_outcome_without_cv_or_jd_text(provider, caplog, fail) -> None:
    if fail:
        provider.error = anthropic.APITimeoutError(request=REQUEST)
    with caplog.at_level(logging.INFO, logger="jd_match.llm"):
        analyze()
    lines = [r.getMessage() for r in caplog.records if r.name == "jd_match.llm"]
    if fail:
        assert len(lines) == 1 and "outcome=APITimeoutError" in lines[0]
    else:
        assert [line.split()[2] for line in lines] == [
            "output=CV",
            "output=JobDescription",
            "output=RewriteSuggestions",
        ]
        assert all("outcome=ok" in line and "duration=" in line for line in lines)
    logged = caplog.text
    for secret in ("Secret Candidate", "Confidential Corp", "Wrote Python services"):
        assert secret not in logged
