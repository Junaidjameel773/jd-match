"""LLM client: send a prompt, get back a validated Pydantic model (structured outputs)."""

import os
from pathlib import Path
from typing import TypeVar

import anthropic
from pydantic import BaseModel

DEFAULT_MODEL = "claude-sonnet-5-5"
MAX_TOKENS = 8192

T = TypeVar("T", bound=BaseModel)


def _load_dotenv(path: Path = Path(".env")) -> None:
    """Load KEY=VALUE lines from .env without overriding variables already set."""
    # ponytail: minimal parser (no interpolation/multiline); swap in python-dotenv if needed
    if not path.is_file():
        return
    for line in path.read_text().splitlines():
        key, sep, value = line.partition("=")
        key = key.strip()
        if sep and key and not key.startswith("#"):
            os.environ.setdefault(key, value.strip().strip("\"'"))


_load_dotenv()


def structured(prompt: str, model_cls: type[T]) -> T:
    """Send `prompt` to the LLM and return its answer as a validated `model_cls` instance."""
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        raise RuntimeError("ANTHROPIC_API_KEY is not set; add it to your environment or .env file")
    client = anthropic.Anthropic(api_key=api_key)
    response = client.messages.parse(
        model=os.environ.get("JD_MATCH_MODEL") or DEFAULT_MODEL,
        max_tokens=MAX_TOKENS,
        messages=[{"role": "user", "content": prompt}],
        output_format=model_cls,
    )
    result = response.parsed_output
    if result is None:
        raise RuntimeError(f"LLM gave no structured output (stop_reason={response.stop_reason})")
    return result
