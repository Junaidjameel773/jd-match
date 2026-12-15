"""Turn raw CV / job-description text into structured schemas with the LLM."""

from jd_match.llm import structured
from jd_match.schemas import CV, JobDescription

SKILL_RULES = """\
Skill names: lowercase canonical names, one skill per entry, no duplicates. Use the common
canonical form (for example "postgres" -> "postgresql", "js" -> "javascript",
"k8s" -> "kubernetes", "react.js" -> "react")."""

CV_PROMPT = """\
Extract the CV below into the given schema.

Rules:
- Extract only what is present in the text. Never invent skills, roles, employers, dates,
  education, or achievements. Leave a field empty if the CV does not state it.
- Keep experience bullets close to the original wording.
- List in `skills` every skill the CV states or clearly demonstrates in its experience.
- {skill_rules}

<cv>
{text}
</cv>"""

JD_PROMPT = """\
Extract the job description below into the given schema.

Rules:
- Extract only what is present in the text. Never invent requirements or responsibilities.
- Put skills described as required, must-have, or essential in `required_skills`.
- Put skills described as preferred, nice to have, a plus, or bonus in `nice_to_have_skills`.
- If the text does not say, treat a skill as required.
- {skill_rules}

<job_description>
{text}
</job_description>"""


def _require_text(text: str, what: str) -> None:
    # Blank input would only invite the model to make something up.
    if not text.strip():
        raise ValueError(f"{what} text is empty")


def parse_cv(text: str) -> CV:
    _require_text(text, "CV")
    return structured(CV_PROMPT.format(skill_rules=SKILL_RULES, text=text), CV)


def parse_jd(text: str) -> JobDescription:
    _require_text(text, "Job description")
    return structured(JD_PROMPT.format(skill_rules=SKILL_RULES, text=text), JobDescription)
