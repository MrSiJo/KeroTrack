"""Causal display levels. Never feed these values back into ingest or alerts."""

from collections import deque
from collections.abc import Sequence
from datetime import datetime, timedelta
from math import fsum
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from kerotrack.clock import CANONICAL_FORMAT
from kerotrack.models.reading import NOISE_SUPPRESSED_SENTINEL, Reading

WINDOW = timedelta(hours=24)
MAX_GAP = timedelta(hours=6)


def _stable_values(rows: Sequence[Reading], capacity_l: float):
    """Yield (litres, percent) in chronological order, using the backtest's local times."""
    window: deque[tuple[datetime, float]] = deque()
    for row in rows:
        if NOISE_SUPPRESSED_SENTINEL in (row.raw_flags or "").lower():
            yield None, None
            continue
        if row.refill_detected == "y":
            window.clear()
        if row.litres_remaining is None:
            yield None, None
            continue
        try:
            now = datetime.fromisoformat(row.date)
        except ValueError:
            yield None, None
            continue
        if window and now - window[-1][0] > MAX_GAP:
            window.clear()
        while window and window[0][0] <= now - WINDOW:
            window.popleft()
        window.append((now, row.litres_remaining))
        values = sorted(value for _, value in window)
        trim = len(values) // 5
        middle = values[trim:len(values) - trim]
        level = fsum(middle) / len(middle)
        yield round(level, 1), round(100 * level / capacity_l, 1) if capacity_l > 0 else None


async def with_stable_levels(
    session: AsyncSession, rows: Sequence[Reading], capacity_l: float
) -> list[dict[str, Any]]:
    """Enrich a contiguous page without changing ORM rows or the requested order."""
    if not rows:
        return []
    ordered = sorted(rows, key=lambda r: (r.date, r.id))
    first = ordered[0]
    # Prime the first window even when the caller requested only the latest row.
    # A single range query suffices for the entire page.
    try:
        since = (datetime.fromisoformat(first.date) - WINDOW).strftime(CANONICAL_FORMAT)
    except ValueError:
        since = first.date
    prefix = (await session.scalars(
        select(Reading)
        .where(
            Reading.date > since,
            (Reading.date < first.date) | ((Reading.date == first.date) & (Reading.id < first.id)),
        )
        .order_by(Reading.date, Reading.id)
    )).all()
    series = [*prefix, *ordered]
    levels = dict(zip(series, _stable_values(series, capacity_l), strict=True))
    columns = Reading.__table__.columns.keys()
    return [
        {
            **{key: getattr(row, key) for key in columns},
            "stable_litres_remaining": levels[row][0],
            "stable_percentage_remaining": levels[row][1],
        }
        for row in rows
    ]
