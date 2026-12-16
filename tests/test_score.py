from jd_match.schemas import CV, JobDescription
from jd_match.score import score


def jd(required: list[str], nice: list[str] | None = None) -> JobDescription:
    return JobDescription(title="Dev", required_skills=required, nice_to_have_skills=nice or [])


def test_perfect_match() -> None:
    cv = CV(skills=["python", "sql", "docker"])
    assert score(cv, jd(["python", "sql"], ["docker"])) == (100, ["python", "sql", "docker"], [])


def test_no_match() -> None:
    cv = CV(skills=["cobol"])
    assert score(cv, jd(["python", "sql"], ["docker"])) == (0, [], ["python", "sql"])


def test_empty_nice_to_have_counts_as_full() -> None:
    # 1 of 2 required: 0.8 * 0.5 + 0.2 * 1.0 = 0.6
    assert score(CV(skills=["python"]), jd(["python", "go"])) == (60, ["python"], ["go"])


def test_case_and_whitespace_are_ignored() -> None:
    cv = CV(skills=["  Python ", "POSTGRESQL"])
    assert score(cv, jd(["python", " PostgreSQL"])) == (100, ["python", " PostgreSQL"], [])


def test_missing_skills_keep_jd_order_and_skip_nice_to_have() -> None:
    cv = CV(skills=["sql"])
    _, _, missing = score(cv, jd(["kubernetes", "sql", "aws", "go"], ["terraform"]))
    assert missing == ["kubernetes", "aws", "go"]


def test_skill_repeated_in_jd_is_matched_once() -> None:
    cv = CV(skills=["python"])
    assert score(cv, jd(["python", "Python"], ["python"])) == (100, ["python"], [])


def test_deterministic() -> None:
    cv, job = CV(skills=["python"]), jd(["python", "go", "rust"], ["docker", "aws"])
    first = score(cv, job)
    assert all(score(cv, job) == first for _ in range(5))
