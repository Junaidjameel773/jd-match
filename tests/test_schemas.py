import pytest
from pydantic import ValidationError

from jd_match.schemas import CV, AnalysisResult, JobDescription


def test_cv_from_dict() -> None:
    cv = CV.model_validate(
        {
            "name": "Ada",
            "summary": "Backend engineer",
            "skills": ["python", "postgresql"],
            "experience": [{"title": "Engineer", "company": "Acme", "bullets": ["Built APIs"]}],
            "education": ["BSc Computer Science"],
        }
    )
    assert cv.experience[0].bullets == ["Built APIs"]
    assert cv.skills == ["python", "postgresql"]


def test_job_description_from_dict() -> None:
    jd = JobDescription.model_validate(
        {"title": "Backend Engineer", "required_skills": ["python"], "nice_to_have_skills": ["go"]}
    )
    assert jd.company is None
    assert jd.required_skills == ["python"]


def test_analysis_result_from_dict() -> None:
    result = AnalysisResult.model_validate(
        {
            "score": 75,
            "matched_skills": ["python"],
            "missing_skills": ["kubernetes"],
            "rewrites": [{"original": "Did stuff", "suggested": "Shipped X", "reason": "Concrete"}],
        }
    )
    assert result.rewrites[0].suggested == "Shipped X"


@pytest.mark.parametrize("score", [0, 100])
def test_analysis_result_accepts_boundary_scores(score: int) -> None:
    assert AnalysisResult(score=score).score == score


@pytest.mark.parametrize("score", [-1, 101])
def test_analysis_result_rejects_out_of_range_score(score: int) -> None:
    with pytest.raises(ValidationError):
        AnalysisResult(score=score)
