# CLAUDE.md

Guidance for AI coding agents working in this repository.

## Project

jd-match: CV vs job-description analyzer. Python 3.11+, uv, FastAPI, Streamlit, LLM with
structured outputs. Source in `src/jd_match/`, tests in `tests/`.

## Rules

1. Only work on public repositories owned by `Junaidjameel773`. Never read, modify, push to,
   or otherwise touch any private repository.
2. One issue per pull request. The PR description must include `Closes #N`.
3. Tests and lint must pass before a PR is opened:
   `uv run ruff check .`, `uv run ruff format --check .`, `uv run pytest`.
4. When a feature ships, update the README Features table and API table (status column).
5. No AI attribution anywhere: no `Co-Authored-By` trailers, no "Generated with" lines, no
   mention of AI tools as authors in commits, PRs, code, or docs.
6. Keep code simple. No speculative abstractions, no unused config, no new dependency when a
   few lines will do.

## Commands

```bash
uv sync
uv run pytest
uv run ruff check .
uv run ruff format .
uv run uvicorn jd_match.api:app --reload
```
