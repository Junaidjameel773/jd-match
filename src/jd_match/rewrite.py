"""Suggest CV bullet rewrites that use the job description's language, via the LLM."""

from pydantic import BaseModel

from jd_match.llm import structured
from jd_match.schemas import CV, JobDescription, Rewrite

REWRITE_PROMPT = """\
You help a candidate tailor their CV to a job. Pick the {limit} CV bullets below that are most
relevant to the job description and rewrite each one using the job description's terminology.

Rules:
- `original` must be copied exactly, character for character, from the CV bullets list.
- Never add skills, tools, technologies, numbers, metrics, or experience that the original
  bullet does not already state. Only rephrase what is there.
- Keep each rewrite to one sentence, similar in length to the original.
- `reason` is one short sentence on how the rewrite better matches the job.
- Return fewer than {limit} rewrites if fewer bullets are relevant; return none if none are.

<job_description>
Title: {title}
Required skills: {required}
Nice-to-have skills: {nice}
Responsibilities:
{responsibilities}
</job_description>

<cv_bullets>
{bullets}
</cv_bullets>"""


class RewriteSuggestions(BaseModel):
    rewrites: list[Rewrite] = []


def suggest_rewrites(cv: CV, jd: JobDescription, limit: int = 5) -> list[Rewrite]:
    """Return at most `limit` rewrites, each for an exact bullet from the CV.

    Suggestions whose `original` is not a CV bullet (after trimming whitespace) are dropped,
    as are repeat suggestions for the same bullet.
    """
    bullets = {b.strip(): b for e in cv.experience for b in e.bullets if b.strip()}
    if limit <= 0 or not bullets:
        return []
    prompt = REWRITE_PROMPT.format(
        limit=limit,
        title=jd.title,
        required=", ".join(jd.required_skills) or "(none)",
        nice=", ".join(jd.nice_to_have_skills) or "(none)",
        responsibilities="\n".join(f"- {r}" for r in jd.responsibilities) or "(none)",
        bullets="\n".join(f"- {b}" for b in bullets.values()),
    )
    kept: dict[str, Rewrite] = {}
    for r in structured(prompt, RewriteSuggestions).rewrites:
        original = bullets.get(r.original.strip())
        if original is not None and original not in kept:
            kept[original] = r.model_copy(update={"original": original})
    return list(kept.values())[:limit]
