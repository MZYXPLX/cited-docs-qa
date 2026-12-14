"""Numbers for the Traces screen: totals and latency over a period.

Days and hours are counted in the reader's time zone. Percentiles are the nearest rank, over
questions that got a reply: one that failed has no time to reply in, but it is still counted as
asked and as paid for.
"""

import math
from bisect import bisect_right
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta, tzinfo

from app.schemas import LatencyBucket, TraceStats

PERIOD_DAYS = {"today": 1, "7d": 7, "30d": 30}


@dataclass(frozen=True)
class Asked:
    """One question, as far as the summary needs it."""

    at: datetime  # with a time zone
    ms: int
    cost_usd: float
    replied: bool


def since(period: str, zone: tzinfo, now: datetime) -> datetime:
    """Midnight, in `zone`, at the start of the period's first day. Today counts as one."""
    first = now.astimezone(zone).date() - timedelta(days=PERIOD_DAYS[period] - 1)
    return _midnight(first, zone)


def summarise(asked: Sequence[Asked], period: str, zone: tzinfo, now: datetime) -> TraceStats:
    hourly = period == "today"
    starts = _hours(asked, zone, now) if hourly else _days(period, zone, now)
    buckets: list[list[Asked]] = [[] for _ in starts]
    for question in asked:
        index = bisect_right(starts, question.at) - 1
        if index >= 0:
            buckets[index].append(question)

    total = sum(question.cost_usd for question in asked)
    return TraceStats(
        questions=len(asked),
        p50_ms=_percentile(asked, 0.5),
        p95_ms=_percentile(asked, 0.95),
        average_cost_usd=total / len(asked) if asked else None,
        total_cost_usd=total,
        bucket="hour" if hourly else "day",
        latency=[
            LatencyBucket(
                start=start,
                questions=len(inside),
                p50_ms=_percentile(inside, 0.5),
                p95_ms=_percentile(inside, 0.95),
            )
            for start, inside in zip(starts, buckets, strict=True)
        ],
    )


def _percentile(asked: Sequence[Asked], share: float) -> int | None:
    times = sorted(question.ms for question in asked if question.replied)
    return times[max(math.ceil(share * len(times)) - 1, 0)] if times else None


def _midnight(day: date, zone: tzinfo) -> datetime:
    return datetime.combine(day, time(), zone).astimezone(UTC)


def _days(period: str, zone: tzinfo, now: datetime) -> list[datetime]:
    today = now.astimezone(zone).date()
    count = PERIOD_DAYS[period]
    return [_midnight(today - timedelta(days=ago), zone) for ago in range(count - 1, -1, -1)]


def _hours(asked: Sequence[Asked], zone: tzinfo, now: datetime) -> list[datetime]:
    """From the hour of today's first question to this hour."""

    def floor(moment: datetime) -> datetime:
        local = moment.astimezone(zone).replace(minute=0, second=0, microsecond=0)
        return local.astimezone(UTC)

    start, last = floor(min((q.at for q in asked), default=now)), floor(now)
    hours = [start]
    while hours[-1] < last:
        hours.append(hours[-1] + timedelta(hours=1))
    return hours
