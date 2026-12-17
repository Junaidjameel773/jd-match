import json
from pathlib import Path

import pytest
import requests
from streamlit.testing.v1 import AppTest

from jd_match import ui

UI_PATH = Path(ui.__file__)
RESULT = {
    "score": 60,
    "matched_skills": ["python"],
    "missing_skills": ["go"],
    "rewrites": [{"original": "Wrote code", "suggested": "Built APIs", "reason": "JD wording"}],
}


def fake_response(status: int, body=None, text: str = "") -> requests.Response:
    response = requests.Response()
    response.status_code = status
    response._content = (json.dumps(body) if body is not None else text).encode()
    return response


@pytest.fixture
def fake_post(monkeypatch):
    calls = []
    reply = {"response": fake_response(200, RESULT)}

    def post(url, **kwargs):
        calls.append((url, kwargs))
        if isinstance(reply["response"], Exception):
            raise reply["response"]
        return reply["response"]

    monkeypatch.setattr(requests, "post", post)
    return calls, reply


def run_app(cv: str = "my cv", jd: str = "the job", rewrites: bool = True) -> AppTest:
    at = AppTest.from_file(str(UI_PATH)).run()
    at.text_area(key="cv_text").input(cv)
    at.text_area(key="jd_text").input(jd)
    at.checkbox[0].set_value(rewrites)
    at.button[0].click()
    return at.run()


def test_pasted_text_shows_results(fake_post) -> None:
    calls, _ = fake_post
    at = run_app()
    assert not at.exception
    assert at.metric[0].value == "60 / 100"
    markdown = " ".join(m.value for m in at.markdown)
    assert "python" in markdown and "go" in markdown
    assert "Built APIs" in markdown
    url, kwargs = calls[0]
    assert url.endswith("/analyze/upload")
    assert kwargs["files"] == {"cv_file": ("cv.txt", b"my cv")}
    assert kwargs["data"] == {"rewrites": "true", "jd_text": "the job"}


def test_rewrites_unchecked_is_sent(fake_post) -> None:
    calls, _ = fake_post
    run_app(rewrites=False)
    assert calls[0][1]["data"]["rewrites"] == "false"


def test_missing_input_shows_error(fake_post) -> None:
    calls, _ = fake_post
    at = run_app(jd="  ")
    assert "Provide both a CV and a job description" in at.error[0].value
    assert calls == []


def test_api_error_shows_detail(fake_post) -> None:
    _, reply = fake_post
    reply["response"] = fake_response(415, {"detail": "Unsupported file type .rtf"})
    at = run_app()
    assert not at.exception
    assert at.error[0].value == "API error 415: Unsupported file type .rtf"


def test_unreachable_api_shows_error(fake_post) -> None:
    _, reply = fake_post
    reply["response"] = requests.ConnectionError("refused")
    at = run_app()
    assert not at.exception
    assert "Could not reach the API" in at.error[0].value


def test_error_message_formats_validation_errors() -> None:
    body = {
        "detail": [
            {"loc": ["body", "cv_text"], "msg": "String should have at least 1 character"},
            {"loc": ["jd_text"], "msg": "too long"},
        ]
    }
    assert ui.error_message(fake_response(422, body)) == (
        "API error 422: cv_text: String should have at least 1 character; jd_text: too long"
    )


def test_error_message_non_json_body() -> None:
    assert ui.error_message(fake_response(502, text="Bad Gateway")) == "API error 502: Bad Gateway"
