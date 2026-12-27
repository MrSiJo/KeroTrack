"""What the MCP tools answer, read from stored rows only.

Nothing here writes to the database or uses the network. Two rules hold for
every answer: something unknown is null, never a guess, and the days
remaining columns of ``analysis_results`` are never returned, because they
hold a cap when the forecast finds no run out date. A run out answer always
comes from the stored projection.
"""

from __future__ import annotations

import logging
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from datetime import UTC, date, datetime, time, timedelta
from typing import Any

from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from kerotrack.analysis.cost import SENSOR_FLAG_MANUAL_EXCLUSION
from kerotrack.analysis.nest_model import daily_heating_hours
from kerotrack.buying.service import FRESH_HOURS, build_summary
from kerotrack.clock import CANONICAL_FORMAT, parse_local
from kerotrack.ingest.nest import load_nest_daily, load_nest_monthly
from kerotrack.ingest.recalc import context_from_settings
from kerotrack.models.analysis_result import AnalysisResult
from kerotrack.models.cost_analysis import CostAnalysis
from kerotrack.models.hdd import HddDatum
from kerotrack.models.reading import Reading, trusted_readings_clause
from kerotrack.models.refill import ActualRefillCost
from kerotrack.models.refill_period import RefillPeriod
from kerotrack.models.runway_projection import RunwayProjection
from kerotrack.projection.comparison import comparison
from kerotrack.projection.service import HORIZON_DAYS, MAX_DAILY_HDD, daily_usage_since
from kerotrack.quotes.models import all_in_ppl
from kerotrack.quotes.store import history
from kerotrack.services.stable_level import with_stable_levels
from kerotrack.settings.service import SettingsService

logger = logging.getLogger(__name__)

MAX_DAYS = 730
MAX_QUOTE_DAYS = 365
MAX_QUOTES = 500
MAX_SUPPLIER_TEXT = 60
GROUPS = ("day", "week", "month")
DAY = timedelta(days=1)
FLAG_WINDOW_HOURS = 48

STATE_MEANINGS = {
    "no_room": "The minimum delivery would not fit in the tank yet.",
    "overdue": "The order by date has passed.",
    "deadline": "The order by date is close.",
    "buy_now": "The best quote is at or below the target price.",
    "wait": "There is room and no deadline, but the price is above the target.",
}
WAIT_WITHOUT_TARGET = "There is room and no deadline, but no target price is set."
WAIT_WITHOUT_QUOTE = (
    "There is room and no deadline, but no current supplier quote to compare with the target."
)
NEVER_CHECKED = "The buying check has not run yet."
NO_LEVEL = "There is no trusted tank level to work from."
UNDECIDED = "The last check could not decide."

# Only the columns named here are ever returned, so a column added to a table
# later stays private until someone lists it. References and free text notes
# are left out on purpose.
COST_COLUMNS = (
    "analysis_date",
    "latest_period_start",
    "latest_period_end",
    "latest_period_days",
    "latest_refill_amount",
    "latest_refill_cost",
    "latest_refill_ppl",
    "latest_total_consumption",
    "latest_total_cost",
    "latest_daily_cost",
    "latest_weekly_cost",
    "latest_monthly_cost",
    "days_since_refill",
    "days_since_period_end",
    "avg_period_cost",
    "avg_period_consumption",
    "avg_daily_cost",
    "avg_weekly_cost",
    "avg_monthly_cost",
    "avg_annual_cost",
    "avg_cost_per_hdd",
    "avg_consumption_per_hdd",
    "avg_cost_per_kwh",
    "avg_daily_energy_kwh",
    "avg_cost_per_heat_unit",
    "total_refill_periods",
    "percentage_with_actual_data",
    "energy_efficiency",
)
PERIOD_COLUMNS = (
    "start_date",
    "end_date",
    "days",
    "total_consumption",
    "average_ppl",
    "total_cost",
    "daily_cost",
    "weekly_cost",
    "monthly_cost",
    "refill_amount_liters",
    "refill_ppl",
    "refill_cost",
    "used_actual_cost",
    "analysis_date",
    "total_hdd",
    "cost_per_hdd",
    "consumption_per_hdd",
)
REFILL_COLUMNS = (
    "refill_date",
    "order_date",
    "actual_volume_litres",
    "actual_ppl",
    "total_cost",
    "entry_date",
)
# What ``_quotes`` needs to see, not what it returns.
QUOTE_COLUMNS = (
    "fetched_at",
    "supplier",
    "kind",
    "litres",
    "delivery_by",
    "delivery_label",
    "urgent",
    "total_inc_vat",
    "fees_inc_vat",
    "ppl_effective",
    "ok",
)


class ReadError(ValueError):
    """A bad argument. The message is written for the person asking."""


# --- shared helpers -------------------------------------------------------


def _listed(items: list[Any], *, truncated: bool = False) -> dict[str, Any]:
    return {"items": items, "count": len(items), "truncated": truncated}


def _columns(row: Any, names: tuple[str, ...]) -> dict[str, Any]:
    return {name: getattr(row, name) for name in names}


def _round(value: float | None, digits: int) -> float | None:
    return None if value is None else round(value, digits)


def _litres(value: float) -> float:
    # Adding zero turns a rounded minus zero into zero.
    return round(value, 1) + 0.0


def _hours_ago(now: datetime, hours: int) -> str:
    """The stored form of a past time, for comparing with stored times."""
    return (now - timedelta(hours=hours)).strftime(CANONICAL_FORMAT)


def _check_days(days: int, limit: int) -> None:
    if not 1 <= days <= limit:
        raise ReadError(f"days must be a whole number from 1 to {limit}.")


def _window(now: datetime, days: int) -> tuple[date, date]:
    """First and last of the ``days`` complete days ending yesterday."""
    today = now.date()
    return today - days * DAY, today - DAY


def _midnight(day: date, now: datetime) -> datetime:
    return datetime.combine(day, time.min, tzinfo=now.tzinfo)


async def _forecast_at(sf: async_sessionmaker) -> str | None:
    async with sf() as session:
        return await session.scalar(select(func.max(RunwayProjection.run_at)))


def _run_out(
    summary: Mapping[str, Any], scenario: str, *, reserve_l: float, forecast_at: str | None
) -> dict[str, Any]:
    """When one scenario of ``build_summary`` reaches the reserve."""
    out: dict[str, Any] = {
        "date": None,
        "beyond_horizon": None,
        "horizon_days": HORIZON_DAYS,
        "reserve_l": reserve_l,
        "level_at_horizon_l": None,
        "scenario": None,
        "forecast_at": None,
        "meaning": "No forecast has been stored yet.",
    }
    found = summary["scenarios"].get(scenario)
    if found is None:
        return out
    out.update(scenario=scenario, forecast_at=forecast_at)
    if found["run_out"]:
        out.update(
            date=found["run_out"],
            beyond_horizon=False,
            meaning=f"The forecast reaches the reserve on {found['run_out']}.",
        )
    else:
        series = found["series"]
        out.update(
            beyond_horizon=True,
            level_at_horizon_l=series[-1][1] if series else None,
            meaning=f"The forecast does not reach the reserve within {HORIZON_DAYS} days.",
        )
    return out


def _price_trend(trend: Mapping[str, Any], target: float | None) -> dict[str, Any]:
    """The trend with its price basis in the names.

    The trend is stored prices with VAT added. Those include delivery and
    fees only when they came from a supplier quote, so they are not called
    all in. The target is the all in trigger, passed in because the trend
    leaves it out when there are no prices.
    """
    return {
        "status": trend["status"],
        "peak_date": trend["peak_date"],
        "peak_inc_vat_ppl": trend["peak_ppl"],
        "current_inc_vat_ppl": trend["current_ppl"],
        "weekly_change_inc_vat_ppl": trend["ppl_per_week"],
        "projected_date": trend["projected_date"],
        "target_all_in_ppl": target,
    }


def _supplier_text(text: str | None) -> str | None:
    """A label from a supplier's site, made short, plain and one line."""
    if text is None:
        return None
    plain = "".join(c for c in text if c.isprintable() or c.isspace())
    return " ".join(plain.split())[:MAX_SUPPLIER_TEXT]


def _supplier_date(text: str | None) -> str | None:
    """The date a supplier gave, or null when it is anything else."""
    try:
        return date.fromisoformat((text or "")[:10]).isoformat()
    except ValueError:
        return None


def _quote(row: Mapping[str, Any]) -> dict[str, Any]:
    total, litres = row["total_inc_vat"], row["litres"]
    return {
        "fetched_at": row["fetched_at"],
        "supplier": row["supplier"],
        "litres": litres,
        "delivery_by": _supplier_date(row["delivery_by"]),
        "delivery_label": _supplier_text(row["delivery_label"]),
        "urgent": bool(row["urgent"]),
        "total_inc_vat": total,
        "fees_inc_vat": row["fees_inc_vat"],
        "all_in_ppl": round(all_in_ppl(total, litres), 4) if total is not None and litres else None,
        "ex_vat_ppl": _round(row["ppl_effective"], 2),
    }


def _quotes(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Priced supplier quotes in the order given.

    The national index shares a supplier name with a real supplier, so it is
    told apart by kind. Failed polls carry no price.
    """
    good = [_quote(r) for r in rows if r["kind"] == "quote" and r["ok"] == 1]
    return _listed(good[:MAX_QUOTES], truncated=len(good) > MAX_QUOTES)


# --- status ---------------------------------------------------------------


async def _flags(session: AsyncSession, now: datetime) -> dict[str, Any]:
    """Leak and refill flags on the recent trusted readings.

    One reading is not enough: a flag marks the change since the reading
    before, so the next one normally does not carry it.
    """
    rows = (
        await session.execute(
            select(Reading.date, Reading.leak_detected, Reading.refill_detected)
            .where(trusted_readings_clause(), Reading.date >= _hours_ago(now, FLAG_WINDOW_HOURS))
            .order_by(Reading.date)
        )
    ).all()
    leaks = [r.date for r in rows if r.leak_detected == "y"]
    fills = [r.date for r in rows if r.refill_detected == "y"]
    return {
        "leak_detected": bool(leaks) if rows else None,
        "leak_seen_at": leaks[-1] if leaks else None,
        "refill_detected": bool(fills) if rows else None,
        "refill_seen_at": fills[-1] if fills else None,
        "window_hours": FLAG_WINDOW_HOURS,
    }


async def _missed_refill(session: AsyncSession, analysis: AnalysisResult, now: datetime) -> bool:
    """Whether a refill is known now that the analysis did not count from."""
    read_to = parse_local(analysis.latest_reading_date)
    if read_to is None or analysis.days_since_refill is None:
        return True
    # It counted whole days, so its refill lies in the day up to this moment.
    counted_to = read_to - analysis.days_since_refill * DAY
    counted_from = counted_to - DAY
    flag_dates = await session.scalars(
        select(Reading.date).where(
            trusted_readings_clause(),
            Reading.refill_detected == "y",
            Reading.date > counted_from.strftime(CANONICAL_FORMAT),
        )
    )
    log_dates = await session.scalars(select(ActualRefillCost.refill_date))

    def known(dates: Iterable[str]) -> list[datetime]:
        # One dated in the future has not happened.
        found = (parse_local(d) for d in dates)
        return [d for d in found if d is not None and counted_from < d <= now]

    flags, logs = known(flag_dates), known(log_dates)

    # Its litres cannot include a fill at or after its last reading.
    if any(flag >= read_to for flag in flags):
        return True

    def has_newer(records: list[datetime], other_kind: list[datetime]) -> bool:
        newer = sorted(d for d in records if d > counted_to)
        # A delivery is often logged days before or after the sensor saw it, so
        # a log and a flag this close are one delivery, as in the cost periods.
        # That pairs one log with one flag: any more are other deliveries.
        if newer and len(newer) == len(records):
            first = newer[0]
            if any(
                other <= counted_to and first - other <= SENSOR_FLAG_MANUAL_EXCLUSION
                for other in other_kind
            ):
                newer.pop(0)
        return bool(newer)

    return has_newer(flags, logs) or has_newer(logs, flags)


async def status(
    sf: async_sessionmaker,
    svc: SettingsService,
    *,
    now: datetime,
    mqtt_connected: bool,
    scheduler_running: bool,
) -> dict[str, Any]:
    """The level now, how fresh it is, the run out date and recent use."""
    capacity_l = (await context_from_settings(svc)).effective_capacity_l
    limit = int(await svc.get("alerts.sensor_silence_minutes") or 0)
    async with sf() as session:
        # A noisy reading still proves the sensor is alive.
        newest_at = await session.scalar(select(func.max(Reading.date)))
        trusted = await session.scalar(
            select(Reading)
            .where(trusted_readings_clause(), Reading.litres_remaining.is_not(None))
            .order_by(desc(Reading.date), desc(Reading.id))
            .limit(1)
        )
        level = None
        if trusted is not None:
            (stable,) = await with_stable_levels(session, [trusted], capacity_l)
            level = {
                "litres": stable["stable_litres_remaining"],
                "percent": stable["stable_percentage_remaining"],
                "raw_litres": trusted.litres_remaining,
                "trusted_reading_at": trusted.date,
            }
        analysis = await session.scalar(
            select(AnalysisResult).order_by(desc(AnalysisResult.latest_analysis_date)).limit(1)
        )
        missed_refill = analysis is not None and await _missed_refill(session, analysis, now)
        flags = await _flags(session, now)

    age: float | None = None
    heard = parse_local(newest_at)
    if heard is not None:
        # In UTC, because two times in one zone subtract by the wall clock
        # and would be an hour out across a clock change.
        age = max((now.astimezone(UTC) - heard.astimezone(UTC)).total_seconds() / 60, 0.0)

    usage = None
    if analysis is not None:
        # With no known refill the stored total counts from the first reading
        # ever, and after a newer refill it counts from the one before. Neither
        # is what these names say.
        since_refill = None if missed_refill else analysis.days_since_refill
        usage = {
            "avg_l_per_day": analysis.avg_daily_consumption_l,
            "hot_water_l_per_day": analysis.estimated_daily_hot_water_consumption_l,
            "heating_l_per_day": analysis.estimated_daily_heating_consumption_l,
            "since_refill_l": (
                analysis.total_consumption_since_refill if since_refill is not None else None
            ),
            "days_since_refill": since_refill,
            "analysed_at": analysis.latest_analysis_date,
        }

    forecast_at = await _forecast_at(sf)
    summary = await build_summary(sf, svc, now=now)
    return {
        "level": level,
        "freshness": {
            "last_reading_at": newest_at,
            "age_minutes": _round(age, 1),
            "stale": age > limit if age is not None and limit > 0 else None,
            "silence_limit_minutes": limit,
            "mqtt_connected": mqtt_connected,
            "scheduler_running": scheduler_running,
        },
        "run_out": _run_out(
            summary,
            summary["active_scenario"],
            reserve_l=float(await svc.get("projection.reserve_l")),
            forecast_at=forecast_at,
        ),
        "usage": usage,
        "flags": flags,
    }


# --- buying and forecast --------------------------------------------------


def _state_meaning(summary: Mapping[str, Any], target: float | None) -> str:
    """What the state of the last check means, without guessing its reason."""
    state = summary["state"]
    if state == "wait" and target is None:
        return WAIT_WITHOUT_TARGET
    if state == "wait" and summary["best"] is None:
        # A recent national index is enough for this state.
        return WAIT_WITHOUT_QUOTE
    if state in STATE_MEANINGS:
        return STATE_MEANINGS[state]
    if summary["updated_at"] is None:
        return NEVER_CHECKED
    return NO_LEVEL if summary["headroom_l"] is None else UNDECIDED


async def buying_advice(
    sf: async_sessionmaker, svc: SettingsService, *, now: datetime
) -> dict[str, Any]:
    """The buy signal, the dates behind it and the current prices."""
    forecast_at = await _forecast_at(sf)
    summary = await build_summary(sf, svc, now=now)
    active = summary["active_scenario"]
    best = summary["best"]
    context = summary["context"]
    # A trigger of 0 turns the target off. It is not a price of nothing.
    trigger = summary["trigger_ppl"]
    target = trigger if trigger is not None and trigger > 0 else None
    # With nothing recent the summary falls back to the last poll of any age.
    fresh_from = _hours_ago(now, FRESH_HOURS)
    fresh = [q for q in summary["quotes"] if q["fetched_at"] >= fresh_from]
    return {
        "state": summary["state"],
        "state_meaning": _state_meaning(summary, target),
        "updated_at": summary["updated_at"],
        "order_by": summary["scenarios"].get(active, {}).get("order_by"),
        "run_out": _run_out(
            summary,
            active,
            reserve_l=float(await svc.get("projection.reserve_l")),
            forecast_at=forecast_at,
        ),
        "headroom_l": summary["headroom_l"],
        "min_order_l": await svc.get("buying.min_order_litres"),
        "trigger_all_in_ppl": target,
        "best_quote": None
        if best is None
        else {
            "fetched_at": best["fetched_at"],
            "supplier": best["supplier"],
            "delivery_label": _supplier_text(best["delivery_label"]),
            "total_inc_vat": best["total_inc_vat"],
            "all_in_ppl": best["ppl"],
            "ex_vat_ppl": best["ppl_effective"],
        },
        "price_trend": _price_trend(summary["price_trend"], target),
        "context": {
            "index_percentile_365d": context["index_percentile_365d"],
            "best_change_30d_ppl": context["best_change_30d"],
            "spread_today_ppl": context["spread_today"],
        },
        "quotes": _quotes(fresh),
    }


async def _comparison(
    sf: async_sessionmaker, svc: SettingsService, today: date
) -> dict[str, Any] | None:
    """The opt in comparison. A fault in it must not cost the user the forecast."""
    try:
        compared = await comparison(sf, svc, today)
        return {
            "enabled": compared["enabled"],
            "latest": compared["latest"],
            "horizons": _listed(compared["horizons"]),
        }
    except Exception:
        logger.exception("mcp: forecast comparison failed")
        return None


async def forecast(
    sf: async_sessionmaker, svc: SettingsService, *, now: datetime
) -> dict[str, Any]:
    """Every scenario of the latest stored projection."""
    forecast_at = await _forecast_at(sf)
    summary = await build_summary(sf, svc, now=now)
    reserve_l = float(await svc.get("projection.reserve_l"))
    scenarios = {
        name: {
            "run_out": _run_out(summary, name, reserve_l=reserve_l, forecast_at=forecast_at),
            "order_by": found["order_by"],
            "next_order_by": found["next_order_by"],
            "weekly_levels": _listed(
                [{"date": day, "litres": litres} for day, litres in found["series"]]
            ),
        }
        for name, found in summary["scenarios"].items()
    }
    return {
        "scenarios": scenarios,
        # Without a projection both would only be defaults.
        "active_scenario": summary["active_scenario"] if scenarios else None,
        "heating_model": summary["heating_model"] if scenarios else None,
        "comparison": await _comparison(sf, svc, now.date()),
    }


async def quotes(
    sf: async_sessionmaker,
    svc: SettingsService,
    *,
    now: datetime,
    days: int,
    supplier: str | None = None,
) -> dict[str, Any]:
    """Supplier quotes, newest first: ``days`` complete days, and today so far."""
    _check_days(days, MAX_QUOTE_DAYS)
    first, _ = _window(now, days)
    rows = [
        _columns(r, QUOTE_COLUMNS)
        for r in reversed(await history(sf, since=_midnight(first, now)))
    ]
    if supplier is not None:
        wanted = supplier.strip().casefold()
        rows = [r for r in rows if r["supplier"].casefold() == wanted]
    return _quotes(rows)


# --- history --------------------------------------------------------------


def _period(day: date, group: str) -> str:
    if group == "month":
        return f"{day:%Y-%m}"
    if group == "week":
        day -= day.weekday() * DAY
    return day.isoformat()


async def usage(
    sf: async_sessionmaker,
    svc: SettingsService,
    *,
    now: datetime,
    days: int,
    group: str,
) -> dict[str, Any]:
    """Litres used per day, week or month, oldest first."""
    _check_days(days, MAX_DAYS)
    if group not in GROUPS:
        raise ReadError("group must be day, week or month.")
    first, last = _window(now, days)
    # The day before the window gives the level its first day starts from.
    found = await daily_usage_since(sf, svc, _midnight(first - DAY, now))
    used: dict[str, list[float]] = defaultdict(list)
    for d in found:
        if first <= d.day <= last:
            used[_period(d.day, group)].append(d.used_l)
    in_window = Counter(_period(first + i * DAY, group) for i in range(days))

    counted = sum(len(v) for v in used.values())
    total = sum(sum(v) for v in used.values())
    items = [
        {
            "period": period,
            "used_l": _litres(sum(values)),
            "days_counted": len(values),
            "days_missing": in_window[period] - len(values),
        }
        for period, values in used.items()
    ]
    return {
        **_listed(items),
        "total_l": _litres(total) if counted else None,
        "avg_l_per_day": round(total / counted, 2) + 0.0 if counted else None,
        "days_counted": counted,
        "days_missing": days - counted,
        "note": (
            f"Complete days from {first} to {last}. Days around a refill, days without "
            "readings and jumps too large to be use are left out and counted in "
            "days_missing, never filled in. A period with no counted day is not listed. "
            "Small negative days are sensor noise."
        ),
    }


async def costs(sf: async_sessionmaker, svc: SettingsService, *, now: datetime) -> dict[str, Any]:
    """The latest cost analysis and every refill period, newest first."""
    async with sf() as session:
        latest = await session.scalar(
            select(CostAnalysis).order_by(desc(CostAnalysis.analysis_date)).limit(1)
        )
        periods = await session.scalars(select(RefillPeriod).order_by(desc(RefillPeriod.end_date)))
        items = [_columns(p, PERIOD_COLUMNS) for p in periods]
    return {
        "latest": _columns(latest, COST_COLUMNS) if latest is not None else None,
        "periods": _listed(items),
    }


async def refills(sf: async_sessionmaker, svc: SettingsService, *, now: datetime) -> dict[str, Any]:
    """Every logged delivery, newest first."""
    async with sf() as session:
        rows = await session.scalars(
            select(ActualRefillCost).order_by(desc(ActualRefillCost.refill_date))
        )
        return _listed([_columns(r, REFILL_COLUMNS) for r in rows])


async def _monthly_degree_days(
    sf: async_sessionmaker, first: date, last: date
) -> list[dict[str, Any]]:
    """Degree days for each month the window touches, oldest first.

    ``days_counted`` is null for a stored monthly total. A month with
    neither kind of row is left out.
    """
    async with sf() as session:
        rows = await session.scalars(
            select(HddDatum)
            .where(
                func.substr(HddDatum.date, 1, 7).between(f"{first:%Y-%m}", f"{last:%Y-%m}"),
                HddDatum.hdd.is_not(None),
            )
            .order_by(HddDatum.date)
        )
        by_month: dict[str, list[float]] = defaultdict(list)
        for r in rows:
            by_month[r.date[:7]].append(float(r.hdd or 0.0))
    out: list[dict[str, Any]] = []
    for month, values in by_month.items():
        # Older rows hold a whole month on its first day. The daily rows
        # beside such a total are already part of it.
        whole = max(values)
        is_total = whole > MAX_DAILY_HDD
        out.append(
            {
                "month": month,
                "degree_days": round(whole if is_total else sum(values), 1),
                "days_counted": None if is_total else len(values),
            }
        )
    return out


async def heating(
    sf: async_sessionmaker, svc: SettingsService, *, now: datetime, days: int
) -> dict[str, Any]:
    """Heating hours per day and degree days per month, oldest first."""
    _check_days(days, MAX_DAYS)
    first, last = _window(now, days)
    monthly = await load_nest_monthly(sf)
    hours = daily_heating_hours(
        first, last, daily=await load_nest_daily(sf, first.isoformat()), monthly=monthly
    )
    # With no data for a calendar month its average is a zero that nobody
    # measured, so those days are left out.
    known = {month[5:7] for month in monthly}
    items = [h for h in hours if h["source"] != "average" or str(h["date"])[5:7] in known]
    return {
        "days": _listed(items),
        "monthly_degree_days": _listed(await _monthly_degree_days(sf, first, last)),
    }
