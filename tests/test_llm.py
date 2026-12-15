from types import SimpleNamespace

import pytest

from jd_match import llm
from jd_match.schemas import JobDescription


class FakeClient:
    """Stands in for anthropic.Anthropic; validates canned JSON like the SDK does."""

    calls: list[dict] = []
    reply = '{"title": "Backend Engineer", "required_skills": ["python"]}'

    def __init__(self, api_key: str) -> None:
        self.messages = self

    def parse(self, **kwargs):
        FakeClient.calls.append(kwargs)
        parsed = kwargs["output_format"].model_validate_json(self.reply) if self.reply else None
        return SimpleNamespace(parsed_output=parsed, stop_reason="end_turn")


@pytest.fixture(autouse=True)
def fake_client(monkeypatch):
    FakeClient.calls = []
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


def test_missing_api_key_raises_at_call_time(monkeypatch) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    with pytest.raises(RuntimeError, match="ANTHROPIC_API_KEY"):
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
    with pytest.raises(RuntimeError, match="no structured output"):
        llm.structured("x", JobDescription)
