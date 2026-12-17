"""LLM client: send a prompt, get back a validated Pydantic model (structured outputs)."""

import logging
import os
import time
from pathlib import Path
from typing import TypeVar

import anthropic
from pydantic import BaseModel, ValidationError

DEFAULT_MODEL = "claude-sonnet-5-5"
MAX_TOKENS = 8192
TIMEOUT_SECONDS = 120  # per attempt
MAX_RETRIES = 2

logger = logging.getLogger(__name__)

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


class LLMError(RuntimeError):
    """An LLM failure, with the HTTP status the API should answer with."""

    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code


# Provider errors -> (HTTP status, detail). First match wins, so subclasses come first.
_ERRORS = [
    (
        (anthropic.APITimeoutError, anthropic.GatewayTimeoutError),
        504,
        "LLM request timed out; try again",
    ),
    (
        (anthropic.RateLimitError, anthropic.OverloadedError, anthropic.ServiceUnavailableError),
        503,
        "LLM provider is rate limiting or overloaded; try again later",
    ),
    (
        (anthropic.AuthenticationError, anthropic.PermissionDeniedError),
        502,
        "LLM provider rejected the API key; check ANTHROPIC_API_KEY",
    ),
    (ValidationError, 502, "LLM returned output that does not match the expected schema"),
    (anthropic.APIConnectionError, 502, "Could not reach the LLM provider"),
    (anthropic.APIError, 502, "LLM provider request failed"),
]


def structured(prompt: str, model_cls: type[T]) -> T:
    """Send `prompt` to the LLM and return its answer as a validated `model_cls` instance.

    Raises LLMError (with an HTTP status) for a missing API key and for provider failures.
    Logs each call's duration and outcome, never the prompt or the answer.
    """
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        raise LLMError(503, "ANTHROPIC_API_KEY is not set; add it to your environment or .env file")
    model = os.environ.get("JD_MATCH_MODEL") or DEFAULT_MODEL
    # The SDK retries connection errors, 408/409/429, and 5xx with backoff.
    client = anthropic.Anthropic(api_key=api_key, timeout=TIMEOUT_SECONDS, max_retries=MAX_RETRIES)
    start = time.monotonic()
    outcome = "ok"
    try:
        response = client.messages.parse(
            model=model,
            max_tokens=MAX_TOKENS,
            messages=[{"role": "user", "content": prompt}],
            output_format=model_cls,
        )
        if response.parsed_output is None:
            raise LLMError(
                502, f"LLM gave no structured output (stop_reason={response.stop_reason})"
            )
        return response.parsed_output
    except LLMError:
        outcome = "no structured output"
        raise
    except Exception as e:
        outcome = type(e).__name__
        for types, status, detail in _ERRORS:
            if isinstance(e, types):
                raise LLMError(status, detail) from e
        raise
    finally:
        logger.info(
            "LLM call output=%s model=%s outcome=%s duration=%.2fs",
            model_cls.__name__,
            model,
            outcome,
            time.monotonic() - start,
        )
