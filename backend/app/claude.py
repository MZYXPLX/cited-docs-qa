"""One structured call to Claude, used by the answerer and the eval's judge."""

import json
import logging
from dataclasses import dataclass
from typing import Any

import anthropic

from app.config import Settings
from app.pricing import Usage

logger = logging.getLogger(__name__)

# Lets the API retry a declined request on a model it picks for the reason it was declined.
FALLBACK_BETA = "server-side-fallback-2026-07-01"


class ClaudeError(Exception):
    """Claude could not be asked, or did not reply. The message is safe to show."""


@dataclass(frozen=True)
class Reply:
    data: dict[str, Any] | None  # None unless the model finished and sent the whole object
    stop_reason: str | None
    model: str  # the model that served it, which after a fallback is not the one asked
    usage: Usage


def make_client(settings: Settings) -> anthropic.Anthropic:
    if settings.anthropic_api_key is None:
        raise ClaudeError("ANTHROPIC_API_KEY is not set. Add it to backend/.env.")
    return anthropic.Anthropic(
        api_key=settings.anthropic_api_key.get_secret_value(),
        timeout=settings.claude_timeout_seconds,
    )


def structured_call(
    client: anthropic.Anthropic,
    *,
    model: str,
    system: str,
    content: str,
    schema: dict[str, Any],
    effort: str,
    max_tokens: int,
    fallback: bool,
) -> Reply:
    request: dict[str, Any] = {
        "model": model,
        "max_tokens": max_tokens,
        # The instructions are the same every time, so they are the part worth caching.
        "system": [{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
        "messages": [{"role": "user", "content": content}],
        "output_config": {"effort": effort, "format": {"type": "json_schema", "schema": schema}},
    }
    try:
        if fallback:
            response = client.beta.messages.create(
                **request, betas=[FALLBACK_BETA], fallbacks="default"
            )
        else:
            response = client.messages.create(**request)
    except anthropic.AuthenticationError as error:
        raise ClaudeError("Claude rejected the API key.") from error
    except anthropic.RateLimitError as error:
        raise ClaudeError("Claude is rate limiting requests. Try again shortly.") from error
    except anthropic.APIStatusError as error:
        logger.error("Claude replied %s: %s", error.status_code, error.message)
        raise ClaudeError(f"Claude replied with an error ({error.status_code}).") from error
    except anthropic.APIConnectionError as error:
        raise ClaudeError("Could not reach Claude.") from error

    cache_write = response.usage.cache_creation_input_tokens or 0
    usage = Usage(
        input_tokens=response.usage.input_tokens,
        output_tokens=response.usage.output_tokens,
        cache_write_tokens=cache_write,
        cache_read_tokens=response.usage.cache_read_input_tokens or 0,
    )
    return Reply(
        data=_read(response),
        stop_reason=response.stop_reason,
        model=response.model,
        usage=usage,
    )


def _read(response: Any) -> dict[str, Any] | None:
    """The object in the reply. A refused or cut-off reply need not match the schema."""
    if response.stop_reason != "end_turn":
        logger.warning("Claude stopped with %s", response.stop_reason)
        return None
    # Thinking blocks may come first, so take the text by type rather than by position.
    text = "".join(block.text for block in response.content if block.type == "text")
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        logger.warning("Claude's reply was not valid JSON")
        return None
    return data if isinstance(data, dict) else None
