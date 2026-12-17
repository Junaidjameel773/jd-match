from types import SimpleNamespace

import anthropic
import httpx2
import pytest

from jd_match import llm
from jd_match.schemas import JobDescription

REQUEST = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")


def status_error(cls, status: int):
    return cls("provider said no", response=httpx2.Response(status, request=REQUEST), body=None)


class FakeClient:
    """Stands in for anthropic.Anthropic; validates canned JSON like the SDK does."""

    calls: list[dict] = []
    init_kwargs: dict = {}
    reply = '{"title": "Backend Engineer", "required_skills": ["python"]}'
    error: Exception | None = None

    def __init__(self, **kwargs) -> None:
        FakeClient.init_kwargs = kwargs
        self.messages = self

    def parse(self, **kwargs):
        FakeClient.calls.append(kwargs)
        if self.error is not None:
            raise self.error
        parsed = kwargs["output_format"].model_validate_json(self.reply) if self.reply else None
        return SimpleNamespace(parsed_output=parsed, stop_reason="end_turn")


@pytest.fixture(autouse=True)
def fake_client(monkeypatch):
    FakeClient.calls = []
    FakeClient.error = None
    monkeypatch.setattr(llm.anthropic, "Anthropic", FakeClient)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.delenv("JD_MATCH_MODEL", raising=False)


def test_structured_returns_validated_model() -> None:
    result = llm.structured("Parse this JD", JobDescription)
    assert isinstance(result, JobDescription)
    assert result.required_skills == ["python"]
    call = FakeClient.calls[0]
    assert call["output_format"] is JobDescription
    assert call["model"] == llm.DEFAULT_MODEL
    assert call["messages"] == [{"role": "user", "content": "Parse this JD"}]


def test_model_from_env(monkeypatch) -> None:
    monkeypatch.setenv("JD_MATCH_MODEL", "claude-haiku-5-5")
    llm.structured("x", JobDescription)
    assert FakeClient.calls[0]["model"] == "claude-haiku-5-5"


def test_client_uses_timeout_and_sdk_retries() -> None:
    llm.structured("x", JobDescription)
    assert FakeClient.init_kwargs == {
        "api_key": "test-key",
        "timeout": llm.TIMEOUT_SECONDS,
        "max_retries": llm.MAX_RETRIES,
    }


def test_missing_api_key_raises_at_call_time(monkeypatch) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    with pytest.raises(llm.LLMError, match="ANTHROPIC_API_KEY") as e:
        llm.structured("x", JobDescription)
    assert e.value.status_code == 503
    assert FakeClient.calls == []


@pytest.mark.parametrize(
    ("error", "status", "detail"),
    [
        (anthropic.APITimeoutError(request=REQUEST), 504, "timed out"),
        (status_error(anthropic.GatewayTimeoutError, 504), 504, "timed out"),
        (status_error(anthropic.RateLimitError, 429), 503, "rate limiting"),
        (status_error(anthropic.OverloadedError, 529), 503, "overloaded"),
        (status_error(anthropic.AuthenticationError, 401), 502, "ANTHROPIC_API_KEY"),
        (anthropic.APIConnectionError(request=REQUEST), 502, "Could not reach"),
        (status_error(anthropic.BadRequestError, 400), 502, "request failed"),
    ],
)
def test_provider_errors_map_to_http_status(monkeypatch, error, status, detail) -> None:
    monkeypatch.setattr(FakeClient, "error", error)
    with pytest.raises(llm.LLMError, match=detail) as e:
        llm.structured("x", JobDescription)
    assert e.value.status_code == status
    assert e.value.__cause__ is error


def test_invalid_structured_output_is_502(monkeypatch) -> None:
    monkeypatch.setattr(FakeClient, "reply", '{"required_skills": "not a list"}')
    with pytest.raises(llm.LLMError, match="does not match the expected schema") as e:
        llm.structured("x", JobDescription)
    assert e.value.status_code == 502


def test_unexpected_errors_propagate(monkeypatch) -> None:
    monkeypatch.setattr(FakeClient, "error", KeyError("bug"))
    with pytest.raises(KeyError):
        llm.structured("x", JobDescription)


def test_load_dotenv(tmp_path, monkeypatch) -> None:
    env = tmp_path / ".env"
    env.write_text('# comment\nJD_MATCH_MODEL="claude-haiku-5-5"\nANTHROPIC_API_KEY=from-file\n\n')
    environ = {"ANTHROPIC_API_KEY": "already-set"}
    monkeypatch.setattr(llm.os, "environ", environ)
    llm._load_dotenv(env)
    assert environ == {"ANTHROPIC_API_KEY": "already-set", "JD_MATCH_MODEL": "claude-haiku-5-5"}


def test_load_dotenv_missing_file(tmp_path) -> None:
    llm._load_dotenv(tmp_path / "nope.env")  # no error


def test_no_structured_output_raises(monkeypatch) -> None:
    monkeypatch.setattr(FakeClient, "reply", "")
    with pytest.raises(llm.LLMError, match="no structured output") as e:
        llm.structured("x", JobDescription)
    assert e.value.status_code == 502
