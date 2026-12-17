import pytest

from jd_match import rewrite
from jd_match.rewrite import RewriteSuggestions, suggest_rewrites
from jd_match.schemas import CV, Experience, JobDescription, Rewrite

BULLETS = [f"Did task {i}" for i in range(8)]
CV_ = CV(skills=["python"], experience=[Experience(title="Dev", company="Acme", bullets=BULLETS)])
JD = JobDescription(
    title="Backend Engineer", required_skills=["python", "go"], responsibilities=["Build APIs"]
)


def rw(original: str) -> Rewrite:
    return Rewrite(original=original, suggested=f"{original} (tailored)", reason="matches JD")


@pytest.fixture
def fake_llm(monkeypatch):
    """Replace the LLM with a canned list of suggestions; record the prompts sent."""
    calls = []

    def install(suggestions: list[Rewrite]) -> list[str]:
        def fake_structured(prompt, model_cls):
            assert model_cls is RewriteSuggestions
            calls.append(prompt)
            return RewriteSuggestions(rewrites=suggestions)

        monkeypatch.setattr(rewrite, "structured", fake_structured)
        return calls

    return install


def test_prompt_contains_bullets_and_jd(fake_llm) -> None:
    calls = fake_llm([])
    suggest_rewrites(CV_, JD, limit=3)
    prompt = calls[0]
    assert all(f"- {b}" in prompt for b in BULLETS)
    assert "Backend Engineer" in prompt
    assert "python, go" in prompt
    assert "- Build APIs" in prompt
    assert "Pick the 3 CV bullets" in prompt


def test_drops_suggestions_not_from_cv(fake_llm) -> None:
    fake_llm([rw("Did task 1"), rw("Invented a bullet"), rw("Did task 2")])
    result = suggest_rewrites(CV_, JD)
    assert [r.original for r in result] == ["Did task 1", "Did task 2"]


def test_original_whitespace_is_normalized_to_cv_bullet(fake_llm) -> None:
    fake_llm([rw("  Did task 3\n")])
    assert [r.original for r in suggest_rewrites(CV_, JD)] == ["Did task 3"]


def test_drops_repeat_suggestions_for_same_bullet(fake_llm) -> None:
    fake_llm([rw("Did task 1"), rw("Did task 1"), rw("Did task 2")])
    assert [r.original for r in suggest_rewrites(CV_, JD)] == ["Did task 1", "Did task 2"]


def test_respects_limit(fake_llm) -> None:
    fake_llm([rw(b) for b in BULLETS])
    assert len(suggest_rewrites(CV_, JD)) == 5
    assert [r.original for r in suggest_rewrites(CV_, JD, limit=2)] == BULLETS[:2]


def test_limit_applies_after_filtering(fake_llm) -> None:
    fake_llm([rw("fake 1"), rw("fake 2"), rw("Did task 0"), rw("Did task 1")])
    assert [r.original for r in suggest_rewrites(CV_, JD, limit=2)] == BULLETS[:2]


@pytest.mark.parametrize(
    ("cv", "limit"), [(CV_, 0), (CV(), 5), (CV(experience=[Experience(title="a", company="b")]), 5)]
)
def test_no_llm_call_without_bullets_or_limit(fake_llm, cv, limit) -> None:
    calls = fake_llm([rw("Did task 0")])
    assert suggest_rewrites(cv, JD, limit=limit) == []
    assert calls == []
