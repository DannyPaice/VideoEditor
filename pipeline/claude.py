"""Single entry point for Claude calls: structured (Pydantic) output, refusal fallback, typed errors."""

from __future__ import annotations

from typing import TypeVar

import anthropic
from pydantic import BaseModel

from . import config

T = TypeVar("T", bound=BaseModel)


class ClaudeUnavailable(RuntimeError):
    """Raised when Claude can't produce a result; callers fall back to rule-based logic."""


def no_credentials(e: Exception) -> bool:
    """With no key/profile at all, the SDK raises a plain TypeError at request time, not AuthenticationError."""
    return isinstance(e, TypeError) and "authentication method" in str(e)


def ask(prompt: str | list, schema: type[T], *, system: str, effort: str = "medium") -> T:
    try:
        client = anthropic.Anthropic()
        resp = client.beta.messages.parse(
            model=config.load()["claude"]["model"],
            max_tokens=16000,
            system=system,
            messages=[{"role": "user", "content": prompt}],
            output_format=schema,
            output_config={"effort": effort},
            # On a safety-classifier decline, the API re-runs the request on a suitable fallback model.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
    except anthropic.AuthenticationError as e:
        raise ClaudeUnavailable("Anthropic credentials rejected (check ANTHROPIC_API_KEY in .env)") from e
    except TypeError as e:
        if not no_credentials(e):
            raise
        raise ClaudeUnavailable("No Anthropic credentials (set ANTHROPIC_API_KEY in .env, or use --handoff)") from e
    except (anthropic.APIStatusError, anthropic.APIConnectionError) as e:
        raise ClaudeUnavailable(f"Claude API error: {e}") from e

    if resp.stop_reason == "refusal":
        raise ClaudeUnavailable(f"Claude declined: {resp.stop_details}")
    if resp.stop_reason == "max_tokens" or resp.parsed_output is None:
        raise ClaudeUnavailable(f"Claude returned no parseable output (stop_reason={resp.stop_reason})")
    return resp.parsed_output
