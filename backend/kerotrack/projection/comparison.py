"""Daily paired forecasts. This module never supplies the live projection."""

from __future__ import annotations

import json
from collections import defaultdict
from datetime import date, datetime, time, timedelta
from statistics import mean
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.ext.asyncio import async_sessionmaker

from kerotrack.ingest.nest import load_nest_daily
from kerotrack.models.reading import Reading, trusted_readings_clause
from kerotrack.models.refill import ActualRefillCost
from kerotrack.models.runway_projection import ForecastPair
from kerotrack.projection.hybrid import fit_and_project
from kerotrack.projection.service import NORMAL, ProjectionBundle
from kerotrack.projection.thermal import temperatures, weather
from kerotrack.services.stable_level import MAX_GAP
from kerotrack.settings.service import SettingsService

DAY = timedelta(days=1)
HORIZONS = (7, 30, 90)


async def levels_since(
    sf: async_sessionmaker, start: date, end: date
) -> dict[date, float]:
    """Complete trailing days only. A missing boundary also breaks a training block."""
    async with sf() as session:
        fills = set((await session.scalars(select(ActualRefillCost.refill_date))).all())
        rows = (
            await session.execute(
                select(Reading.date, Reading.litres_remaining, Reading.refill_detected)
                .where(
                    Reading.date >= (start - 6 * DAY).isoformat(),
                    Reading.date < end.isoformat(),
                    trusted_readings_clause(),
                )
                .order_by(Reading.date)
            )
        ).all()
    blocked = set()
    samples = defaultdict(list)
    for stamp, litres, refill in rows:
        when = datetime.fromisoformat(stamp)
        if refill == "y":
            fills.add(stamp[:10])
        if litres is not None:
            samples[when.date()].append((when, litres))
    for fill in fills:
        blocked.update(date.fromisoformat(fill[:10]) + i * DAY for i in range(6))
    levels = {}
    for day, points in samples.items():
        if day < start or day in blocked or len(points) < 8:
            continue
        midnight = datetime.combine(day, time.min)
        times = [midnight, *(t for t, _ in points), midnight + DAY]
        if any(b - a > MAX_GAP for a, b in zip(times, times[1:])):
            continue
        values = sorted(v for _, v in points)
        trim = len(values) // 5
        levels[day + DAY] = round(mean(values[trim:-trim]), 1)
    return levels


async def capture(
    sf: async_sessionmaker, svc: SettingsService, bundle: ProjectionBundle
) -> None:
    config = await svc.get("projection.hybrid")
    if not config or NORMAL not in bundle.outcomes:
        return
    today = bundle.run_at.date()
    first = date.fromisoformat(config["installed"]) + DAY
    if today < first:
        return
    key = today.isoformat()
    async with sf() as session:
        if await session.get(ForecastPair, key):
            return
    lat, lon = float(config["latitude"]), float(config["longitude"])
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError("Invalid forecast coordinates")
    start = max(first, today - 120 * DAY)
    normal = bundle.outcomes[NORMAL]
    nest = await load_nest_daily(sf, start.isoformat())
    result = fit_and_project(
        start=today,
        normal=normal.series,
        hw=bundle.hw_by_weekday,
        levels=await levels_since(sf, start, today),
        nest={date.fromisoformat(k): v for k, v in nest.items() if k < key},
        temperatures=await temperatures(sf, start, today),
        forecast=await weather(today, lat, lon),
        seasonal_rate=bundle.l_per_heating_hour,
    )
    reserve = float(await svc.get("projection.reserve_l"))
    run_out = next((d.isoformat() for d, v in result.series if v <= reserve), None)
    snapshot = {
        "date": key,
        "mode": result.mode,
        "reason": result.reason,
        "current_run_out": normal.run_out.isoformat() if normal.run_out else None,
        "hybrid_run_out": run_out,
        "diagnostics": result.diagnostics,
        "start_l": normal.series[0][1],
        "draws": {
            str(n): [
                round(series[0][1] - series[n][1], 2)
                for series in (normal.series, result.series)
            ]
            for n in HORIZONS
        },
    }
    async with sf() as session:
        await session.execute(
            insert(ForecastPair)
            .values(
                day=key,
                run_at=bundle.run_at.isoformat(),
                snapshot=json.dumps(snapshot, allow_nan=False),
            )
            .on_conflict_do_nothing(index_elements=["day"])
        )
        await session.commit()


def score(pair: dict, days: int, levels: dict[date, float], today: date) -> dict:
    start = date.fromisoformat(pair["date"])
    end = start + days * DAY
    current, hybrid = pair["draws"][str(days)]
    actual = None
    if pair["mode"] != "weather":
        status = "fallback"
    elif end > today:
        status = "pending"
    elif any(start + i * DAY not in levels for i in range(days + 1)):
        status = "excluded"
    else:
        actual = round(levels[start] - levels[end], 1)
        status = "scored"
    return dict(
        date=pair["date"],
        current_l=current,
        hybrid_l=hybrid,
        actual_l=actual,
        status=status,
    )


async def comparison(
    sf: async_sessionmaker, svc: SettingsService, today: date
) -> dict[str, Any]:
    enabled = bool(await svc.get("projection.hybrid"))
    out: dict[str, Any] = dict(enabled=enabled, latest=None, horizons=[], history=[])
    if not enabled:
        return out
    async with sf() as session:
        rows = (
            await session.scalars(
                select(ForecastPair.snapshot)
                .where(ForecastPair.day <= today.isoformat())
                .order_by(ForecastPair.day.desc())
                .limit(365)
            )
        ).all()
    if not rows:
        return out
    pairs = [json.loads(row) for row in rows]
    out["latest"] = {
        k: pairs[0][k]
        for k in ("date", "mode", "reason", "current_run_out", "hybrid_run_out")
    }
    levels = await levels_since(sf, date.fromisoformat(pairs[-1]["date"]) - DAY, today)
    for n in HORIZONS:
        scores = [score(p, n, levels, today) for p in pairs]
        if n == 7:
            out["history"] = scores
        done = [s for s in scores if s["status"] == "scored"]
        pending = sum(s["status"] == "pending" for s in scores)
        stats = dict(
            days=n,
            count=len(done),
            pending=pending,
            excluded=len(scores) - len(done) - pending,
        )
        for name in ("current", "hybrid"):
            field = name + "_l"
            stats[field] = scores[0][field]
            errors = [s[field] - s["actual_l"] for s in done]
            stats[name + "_mae"] = round(mean(map(abs, errors)), 2) if errors else None
            stats[name + "_bias"] = round(mean(errors), 2) if errors else None
        out["horizons"].append(stats)
    return out
