<div align="center">

# jd-match

**Compare your CV against a job description: get a match score, the skills you're missing, and rewritten CV bullets that fit the role.**

[![CI](https://github.com/Junaidjameel773/jd-match/actions/workflows/ci.yml/badge.svg)](https://github.com/Junaidjameel773/jd-match/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11%2B-blue)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)
![Status](https://img.shields.io/badge/status-active%20development-orange)

</div>

## Overview

jd-match takes a CV and a job description, extracts both into structured data with an LLM
(structured outputs, validated by Pydantic), and compares them. You get a match score, a list
of required skills the CV does not show, and concrete suggestions for rewriting CV bullets so
they reflect the job's language without inventing experience.

It ships as a FastAPI service with a small Streamlit front end.

## Features

| Feature | Description | Status |
| --- | --- | --- |
| Health endpoint | `GET /health` returns service status and version | Shipped |
| CV / JD text extraction | Read PDF, DOCX, and plain-text uploads | Shipped |
| Structured parsing | LLM turns CV and JD into typed skills, experience, and requirements | Shipped |
| Match score | Deterministic 0-100 score from required and nice-to-have skill overlap | Shipped |
| Missing skills | Required skills from the JD not evidenced in the CV | Shipped |
| Bullet rewrites | Suggested CV bullet rewrites targeted at the JD | Shipped |
| REST API | `POST /analyze` for text and file input | Shipped |
| Web UI | Streamlit app for upload and results | Shipped |
| Docker | Container images and compose file for API and UI | Shipped |

## Architecture

```mermaid
flowchart LR
    UI[Streamlit UI] -->|HTTP| API[FastAPI service]
    Client[API client] -->|HTTP| API
    API --> Extract[Text extraction<br/>PDF / DOCX / TXT]
    Extract --> Parse[LLM structured parsing<br/>CV + JD schemas]
    Parse --> Score[Match scoring<br/>+ missing skills]
    Parse --> Rewrite[LLM bullet rewrites]
    Score --> Result[Analysis result JSON]
    Rewrite --> Result
    Parse <-->|structured outputs| LLM[(LLM provider)]
    Rewrite <--> LLM
```

## Quick start

Requires Python 3.11+ and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/Junaidjameel773/jd-match.git
cd jd-match
uv sync
cp .env.example .env   # add your API key
uv run uvicorn jd_match.api:app --reload
```

Then open http://localhost:8000/health or the interactive docs at http://localhost:8000/docs.

To use the web UI, keep the API running and start Streamlit in a second terminal:

```bash
uv run streamlit run src/jd_match/ui.py
```

It opens at http://localhost:8501. Upload or paste a CV and a job description, then click
**Analyze**. The UI talks to the API at `JD_MATCH_API_URL` (default `http://localhost:8000`).

### Docker

```bash
cp .env.example .env   # add your API key
docker compose up --build
```

This builds one image and starts two services: the API at http://localhost:8000 and the UI at
http://localhost:8501. Both read `.env`; the UI reaches the API over the compose network.

## Configuration

Settings are read from environment variables (or a `.env` file).

| Variable | Description | Default |
| --- | --- | --- |
| `ANTHROPIC_API_KEY` | API key for the LLM provider | (required for LLM features) |
| `JD_MATCH_MODEL` | Model used for parsing and rewrites | `claude-sonnet-5-5` |
| `JD_MATCH_API_URL` | API base URL used by the Streamlit UI | `http://localhost:8000` |

## API

| Method | Path | Description | Status |
| --- | --- | --- | --- |
| `GET` | `/health` | Service status and version | Shipped |
| `POST` | `/analyze` | Analyze CV and JD supplied as text | Shipped |
| `POST` | `/analyze/upload` | Analyze CV and JD supplied as files | Shipped |

Examples:

```bash
curl http://localhost:8000/health
# {"status":"ok","version":"0.0.1"}

curl -X POST http://localhost:8000/analyze \
  -H 'Content-Type: application/json' \
  -d '{"cv_text": "Python developer, 5 years of PostgreSQL...", "jd_text": "Backend engineer. Must have Python, Go..."}'
# {"score":60,"matched_skills":["python"],"missing_skills":["go"],"rewrites":[]}
```

`cv_text` and `jd_text` must be non-blank and at most 50,000 characters each (otherwise 422).
`rewrites` (default `true`) returns up to 5 suggested rewrites of CV bullets, each with the
`original` bullet, a `suggested` version in the JD's language, and a `reason`; set it to
`false` to skip that LLM call.

`/analyze/upload` takes multipart form data: a `cv_file` plus either a `jd_file` or a `jd_text`
field. Files must be `.pdf`, `.docx`, `.txt`, or `.md` (otherwise 415) and at most 5 MB
(otherwise 413).

```bash
curl -X POST http://localhost:8000/analyze/upload \
  -F cv_file=@cv.pdf \
  -F jd_file=@job.txt
```

LLM failures return a short `detail` message: `503` when `ANTHROPIC_API_KEY` is missing or the
provider is rate limiting or overloaded, `504` when the request times out (120 s per attempt),
and `502` for other provider errors, including output that does not match the schema. Failed
calls are retried twice by the SDK first. Each LLM call's duration and outcome is logged (never
the CV or JD text).

## Development

```bash
uv sync                    # install dependencies
uv run pytest              # run tests
uv run pytest -m live      # opt-in smoke test against the real LLM (needs ANTHROPIC_API_KEY)
uv run ruff check .        # lint
uv run ruff format .       # format
uv run uvicorn jd_match.api:app --reload   # run the API locally
```

CI runs `ruff check`, `ruff format --check`, and `pytest` on every push and pull request. The
live LLM test is skipped there and by default locally.

## Roadmap

**v0.1 - Core analysis**
- Pydantic schemas for CV, JD, and analysis result
- Text extraction from PDF, DOCX, and TXT
- LLM client with structured outputs
- Structured CV and JD parsing
- Match scoring and missing-skills detection

**v0.2 - API and UI**
- `POST /analyze` and `POST /analyze/upload` endpoints
- CV bullet rewrite suggestions
- Streamlit UI

**v0.3 - Ship-ready**
- Error handling, retries, and timeouts for LLM calls
- Docker images and docker-compose
- End-to-end smoke test and complete usage docs

See the [issues](https://github.com/Junaidjameel773/jd-match/issues) and
[milestones](https://github.com/Junaidjameel773/jd-match/milestones) for details.

## License

Released under the [MIT License](LICENSE).
