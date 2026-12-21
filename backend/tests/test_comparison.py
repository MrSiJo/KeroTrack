from datetime import date, datetime, timedelta
from types import SimpleNamespace

from kerotrack.models.reading import Reading
from kerotrack.models.refill import ActualRefillCost
from kerotrack.projection import comparison as comp


def make_rows(first, n):
    for i in range(n):
        for hour in range(24):
            yield Reading(
                date=f"{first + timedelta(days=i)} {hour:02}:00:00",
                id="test",
                litres_remaining=900 - 3 * i if hour else 100,
            )


async def test_levels_respect_settling_and_gaps(sf):
    d = date(2026, 1, 1)
    async with sf() as s:
        s.add_all([r for r in make_rows(d, 12) if not r.date.startswith("2026-01-10")])
        s.add(ActualRefillCost(refill_date="2026-01-02"))
        await s.commit()
    levels = await comp.levels_since(sf, d, d + timedelta(days=12))
    assert levels[d + timedelta(days=1)] == 900
    assert date(2026, 1, 8) not in levels
    assert levels[date(2026, 1, 9)] == 879
    assert date(2026, 1, 11) not in levels


async def test_daily_freeze_and_scoring(sf, seeded_settings, monkeypatch):
    d = date(2026, 1, 10)
    svc = seeded_settings
    assert not (await comp.comparison(sf, svc, d))["enabled"]
    await svc.set(
        "projection.hybrid",
        {"installed": "2025-12-01", "latitude": 50, "longitude": 0},
        source="cli",
    )
    async with sf() as s:
        s.add_all(make_rows(d - timedelta(days=1), 10))
        await s.commit()

    def series(rate):
        return [(d + timedelta(days=i), 900 - rate * i) for i in range(366)]

    async def weather(*args):
        return {}

    monkeypatch.setattr(comp, "weather", weather)
    monkeypatch.setattr(
        comp,
        "fit_and_project",
        lambda **kw: SimpleNamespace(
            series=series(3), mode="weather", reason=None, diagnostics={}
        ),
    )
    normal = SimpleNamespace(series=series(2), run_out=None)
    bundle = SimpleNamespace(
        run_at=datetime(2026, 1, 10, 7),
        outcomes={"normal": normal},
        hw_by_weekday={},
        l_per_heating_hour=1,
    )
    await comp.capture(sf, svc, bundle)
    normal.series = series(5)
    await comp.capture(sf, svc, bundle)
    summary = await comp.comparison(sf, svc, d)
    assert summary["horizons"][0]["pending"] == 1
    assert summary["horizons"][0]["current_l"] == 14
    result = await comp.comparison(sf, svc, d + timedelta(days=7))
    week = result["horizons"][0]
    assert week["count"] == 1
    assert week["hybrid_mae"] == 0
    assert week["current_bias"] == -7
    assert result["history"][0]["actual_l"] == 21
    async with sf() as s:
        s.add(ActualRefillCost(refill_date="2026-01-14"))
        await s.commit()
    week = (await comp.comparison(sf, svc, d + timedelta(days=7)))["horizons"][0]
    assert week["excluded"] == 1 and week["current_mae"] is None
