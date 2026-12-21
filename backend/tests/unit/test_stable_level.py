from datetime import datetime, timedelta

import pytest
from sqlalchemy import select

from kerotrack.models.reading import Reading
from kerotrack.services.stable_level import with_stable_levels


def sample(hour, litres, **kwargs):
    stamp = datetime(2026, 1, 1) + timedelta(hours=hour)
    return Reading(date=str(stamp), id="sensor", litres_remaining=litres, **kwargs)


@pytest.mark.asyncio
async def test_trims_each_tail_and_preserves_raw_event_and_order(sf):
    rows = [sample(i, n) for i, n in enumerate([10, 400, 410, 420, 1000])]
    rows[-1].leak_detected = "y"
    async with sf() as session:
        session.add_all(rows)
        await session.flush()
        result = await with_stable_levels(session, rows[::-1], 1250)
        assert result[0]["stable_litres_remaining"] == 410
        assert result[0]["stable_percentage_remaining"] == 32.8
        assert result[0]["litres_remaining"] == rows[-1].litres_remaining == 1000
        assert result[0]["leak_detected"] == "y"
        assert result[-2]["stable_litres_remaining"] == 205
        assert result[-1]["stable_litres_remaining"] == 10


@pytest.mark.asyncio
async def test_rolling_window_with_pagination_and_suppressed_echo(sf):
    rows = [sample(i, n) for i, n in [(0, 200), (6, 300), (12, 400), (18, 500), (24, 600)]]
    async with sf() as session:
        session.add_all(rows + [sample(22, 1200, raw_flags="144:noise_suppressed")])
        await session.flush()
        page = (await session.scalars(select(Reading).order_by(Reading.date.desc()).limit(2))).all()
        result = await with_stable_levels(session, page, 1000)
        assert result[0]["stable_litres_remaining"] == 450
        assert result[1]["stable_litres_remaining"] is None


@pytest.mark.asyncio
async def test_refill_and_long_gap_restart_even_across_page_boundary(sf):
    rows = [sample(0, 100), sample(1, 950, refill_detected="y"), sample(2, 940),
            sample(6, 1100, raw_flags="noise_suppressed"), sample(9, 930)]
    async with sf() as session:
        session.add_all(rows)
        await session.flush()
        result = await with_stable_levels(session, rows, 1000)
        assert [r["stable_litres_remaining"] for r in result] == [100, 950, 945, None, 930]
        assert await with_stable_levels(session, rows[2:], 1000) == result[2:]
