"""Demo mode: what protects a public copy of the app (D11).

DEMO_MODE is off by default, and nothing here then applies. When it is on:

- nothing can be changed: a question is the only thing that may be sent (see `app.main`);
- a question has a length cap, questions have a rate limit, and a day has a spend cap;
- a visitor sees only the traces of their own questions, and old traces are deleted.

A visitor is a random id that the page keeps in the browser and sends with each request. Anyone
can send a new one, so it says nothing about who they are. The rate limit therefore also counts
all visitors together, and the spend cap holds whatever is sent.
"""

import asyncio
import logging
import math
import threading
import time
import uuid
from collections import deque
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from typing import Annotated

from fastapi import Header, HTTPException, status
from sqlalchemy import Engine, delete, func, select
from sqlalchemy.orm import Session

from app.config import Settings
from app.models import Trace

logger = logging.getLogger(__name__)

VISITOR_HEADER = "X-Visitor-Id"

READ_ONLY = (
    "This is a public demo, so documents and settings cannot be changed here. To try that, run "
    "Cited Docs on your own computer: the README says how."
)
ONE_MODEL = "The demo answers with one model, so another cannot be chosen here."
OVER_BUDGET = (
    "The demo's budget for today is used up. It starts again at midnight UTC. To ask more now, "
    "run Cited Docs on your own computer: the README says how."
)


def get_visitor(
    visitor: Annotated[
        uuid.UUID | None,
        Header(
            alias=VISITOR_HEADER,
            description="A random id for the browser. In demo mode, its traces are the ones shown.",
        ),
    ] = None,
) -> uuid.UUID | None:
    return visitor


class RateLimiter:
    """The questions taken lately, from each visitor and from all together. Kept in memory: the
    demo is one API process, and a restart forgets."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._lock = threading.Lock()
        self._taken: deque[tuple[float, str]] = deque()  # never longer than the total limit

    def admit(self, visitor: str, *, per_visitor: int, total: int, window: float) -> float:
        """0 when the question may be asked, which counts it. Otherwise the seconds until it
        may be; a refused question is not counted."""
        with self._lock:
            now = self._clock()
            while self._taken and self._taken[0][0] <= now - window:
                self._taken.popleft()
            own = [at for at, who in self._taken if who == visitor]
            full = []  # for each limit reached, when the question that has to lapse was asked
            if len(own) >= per_visitor:
                full.append(own[-per_visitor])
            if len(self._taken) >= total:
                full.append(self._taken[-total][0])
            if full:
                return max(full) + window - now
            self._taken.append((now, visitor))
            return 0.0


@lru_cache
def get_limiter() -> RateLimiter:
    return RateLimiter()


def spent_today(session: Session, now: datetime) -> float:
    """US dollars in the traces since midnight UTC, on every channel."""
    midnight = now.astimezone(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    cost = (
        Trace.embed_cost_usd
        + Trace.retrieve_cost_usd
        + Trace.generate_cost_usd
        + Trace.check_cost_usd
    )
    return session.scalar(
        select(func.coalesce(func.sum(cost), 0.0)).where(Trace.created_at >= midnight)
    )


def check_question(
    session: Session,
    settings: Settings,
    limiter: RateLimiter,
    question: str,
    visitor: uuid.UUID | None,
) -> None:
    """Refuse, with 429, a question the demo will not take. A question that passes counts
    towards the rate limit. Requests with no visitor id count as one visitor."""
    if len(question) > settings.demo_question_max_chars:
        raise _too_many(
            f"The demo takes questions of up to {settings.demo_question_max_chars} characters. "
            "Shorten yours and ask again."
        )
    if spent_today(session, datetime.now(UTC)) >= settings.demo_daily_spend_usd:
        raise _too_many(OVER_BUDGET)
    wait = limiter.admit(
        str(visitor or ""),
        per_visitor=settings.demo_visitor_questions,
        total=settings.demo_total_questions,
        window=settings.demo_rate_window_seconds,
    )
    if wait:
        minutes = math.ceil(wait / 60)
        raise _too_many(
            "The demo takes only so many questions at a time. Try again in about "
            f"{minutes} {'minute' if minutes == 1 else 'minutes'}.",
            retry_after=math.ceil(wait),
        )


def _too_many(detail: str, retry_after: int | None = None) -> HTTPException:
    headers = None if retry_after is None else {"Retry-After": str(retry_after)}
    return HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, detail, headers)


# Old traces


def prune(engine: Engine, days: int) -> int:
    """Delete the traces older than `days` days, and say how many there were."""
    cutoff = datetime.now(UTC) - timedelta(days=days)
    with Session(engine) as session:
        deleted = session.execute(delete(Trace).where(Trace.created_at < cutoff)).rowcount
        session.commit()
    return deleted


def prune_and_log(engine: Engine, days: int) -> None:
    """`prune`, for the running API: a failure is logged and the next turn tries again."""
    try:
        if deleted := prune(engine, days):
            logger.info("Deleted %d traces older than %d days", deleted, days)
    except Exception:
        logger.exception("Could not delete old traces")


async def prune_every(seconds: float, engine: Engine, days: int) -> None:
    """Delete old traces at once, then every `seconds` until cancelled."""
    while True:
        await asyncio.to_thread(prune_and_log, engine, days)
        await asyncio.sleep(seconds)
