"""What a call to a model cost, from the prices in the settings."""

import logging
from dataclasses import dataclass

from app.config import Settings

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Usage:
    """Tokens billed by one call. `input_tokens` leaves out what the prompt cache handled."""

    input_tokens: int = 0
    output_tokens: int = 0
    cache_write_tokens: int = 0
    cache_read_tokens: int = 0

    @property
    def total_input_tokens(self) -> int:
        return self.input_tokens + self.cache_write_tokens + self.cache_read_tokens


def cost_usd(
    settings: Settings, model: str, usage: Usage, *, requested: str | None = None
) -> float:
    """`requested` prices a reply served by a model we have no price for, after a fallback."""
    price = settings.model_prices.get(model)
    if price is None:
        logger.warning("No price for %s; charging it as %s", model, requested)
        price = settings.model_prices[requested or model]
    return (
        usage.input_tokens * price.input
        + usage.output_tokens * price.output
        + usage.cache_write_tokens * price.cache_write
        + usage.cache_read_tokens * price.cache_read
    ) / 1_000_000
