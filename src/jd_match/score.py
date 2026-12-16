"""Deterministic, LLM-free match scoring between a CV and a job description."""

from jd_match.schemas import CV, JobDescription


def _norm(skill: str) -> str:
    return skill.strip().casefold()


def _hit_ratio(wanted: list[str], have: set[str]) -> float:
    if not wanted:
        return 1.0
    return sum(_norm(s) in have for s in wanted) / len(wanted)


def score(cv: CV, jd: JobDescription) -> tuple[int, list[str], list[str]]:
    """Return (score 0-100, matched JD skills, missing required skills), lists in JD order.

    score = round(100 * (0.8 * required_hit_ratio + 0.2 * nice_hit_ratio)); an empty list
    counts as a ratio of 1.0. Skill names are compared trimmed and casefolded.
    """
    have = {_norm(s) for s in cv.skills}
    required, nice = jd.required_skills, jd.nice_to_have_skills
    value = round(100 * (0.8 * _hit_ratio(required, have) + 0.2 * _hit_ratio(nice, have)))
    # A JD may repeat a skill (e.g. in both lists); report each matched skill once.
    matched: dict[str, str] = {}
    for s in required + nice:
        if _norm(s) in have:
            matched.setdefault(_norm(s), s)
    missing = [s for s in required if _norm(s) not in have]
    return value, list(matched.values()), missing
