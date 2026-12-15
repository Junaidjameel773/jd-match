import pytest

from jd_match import parse
from jd_match.schemas import CV, JobDescription


@pytest.fixture
def calls(monkeypatch):
    """Replace the LLM with a fake that records the prompt and returns a minimal model."""
    recorded = []
    canned = {CV: CV(skills=["python"]), JobDescription: JobDescription(title="Engineer")}

    def fake_structured(prompt, model_cls):
        recorded.append(prompt)
        return canned[model_cls]

    monkeypatch.setattr(parse, "structured", fake_structured)
    return recorded


def test_parse_cv(calls) -> None:
    cv = parse.parse_cv("Ada Lovelace, Python developer")
    assert isinstance(cv, CV)
    assert "Ada Lovelace, Python developer" in calls[0]
    assert "Never invent" in calls[0]


def test_parse_jd(calls) -> None:
    jd = parse.parse_jd("Senior Engineer. Must have Go.")
    assert isinstance(jd, JobDescription)
    assert "Senior Engineer. Must have Go." in calls[0]
    assert "nice_to_have_skills" in calls[0]


@pytest.mark.parametrize("fn", [parse.parse_cv, parse.parse_jd])
def test_blank_input_raises_without_llm_call(calls, fn) -> None:
    with pytest.raises(ValueError, match="empty"):
        fn("  \n\t ")
    assert calls == []


def test_input_with_braces_is_kept_verbatim(calls) -> None:
    parse.parse_cv("Wrote {templated} configs")
    assert "Wrote {templated} configs" in calls[0]
