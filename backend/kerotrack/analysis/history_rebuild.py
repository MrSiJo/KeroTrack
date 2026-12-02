"""Recompute every stored reading with the current ingest code.

`readings` keeps the sensor's raw air gap and temperature, so the derived
columns (litres, usage, percentage, costs, refill/leak flags and the noise
stamp) can be recomputed whenever the conversion changes, for example after
a `tank.profile` calibration. The replay feeds each row through the same
`recalc.process()` the live ingest uses, tracking the trusted baseline and
the newest row exactly as `ingest/mqtt.py::_load_previous` does, so the
rebuilt history is what today's code would have stored live.

Dry run by default. After `apply=True`, run `rebuild-costs --apply`, the
analysis job and the buying job so the derived tables follow.
"""

from __future__ import annotations

import dataclasses
import logging
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import asc, select
from sqlalchemy.ext.asyncio import async_sessionmaker

from kerotrack.ingest.recalc import (
    NOISE_SUPPRESSED_SENTINEL,
    PreviousReading,
    context_from_settings,
    depth_to_litres,
    process,
)
from kerotrack.models.reading import Reading
from kerotrack.models.refill import ActualRefillCost
from kerotrack.settings.service import SettingsService

logger = logging.getLogger(__name__)

_FMT = "%Y-%m-%d %H:%M:%S"

# Columns the replay owns. Inputs (date, id, temperature, air_gap_cm,
# current_ppl) and the HDD/seasonal columns are never touched.
_FLOAT_COLUMNS = (
    "litres_remaining",
    "litres_used_since_last",
    "percentage_remaining",
    "oil_depth_cm",
    "litres_to_order",
)
_TEXT_COLUMNS = (
    "cost_used",
    "cost_to_fill",
    "refill_detected",
    "leak_detected",
    "raw_flags",
)
_INT_COLUMNS = ("bars_remaining",)


def _base_status(raw_flags: str | None) -> str | None:
    """The sensor's status byte as stored, without the noise stamp."""
    if raw_flags is None:
        return None
    parts = [p for p in str(raw_flags).split(":") if p and p != NOISE_SUPPRESSED_SENTINEL]
    return ":".join(parts) if parts else None


def _changed(old: Any, new: Any, column: str) -> bool:
    if column in _FLOAT_COLUMNS:
        if old is None or new is None:
            return old is not new
        return abs(float(old) - float(new)) > 0.05
    if column in _INT_COLUMNS:
        return (None if old is None else int(old)) != (None if new is None else int(new))
    return (None if old is None else str(old)) != (None if new is None else str(new))


def _is_suppressed(raw_flags: Any) -> bool:
    return NOISE_SUPPRESSED_SENTINEL in str(raw_flags or "")


def _delivery_checks(
    rows: list[Reading],
    refills: list[ActualRefillCost],
    *,
    height_cm: float,
    capacity_l: float,
    profile: tuple[tuple[float, float], ...],
) -> list[dict[str, Any]]:
    """For each logged delivery, compare metered litres with the profile.

    Finds the largest single step up in oil depth from 14 days before to 2
    days after the logged date, then converts the depth before and after
    through the profile.
    """
    checks: list[dict[str, Any]] = []
    series: list[tuple[datetime, float]] = []
    for r in rows:
        if r.air_gap_cm is None:
            continue
        try:
            series.append((datetime.strptime(r.date, _FMT), height_cm - float(r.air_gap_cm)))
        except ValueError:
            continue
    for refill in refills:
        if not refill.actual_volume_litres:
            continue
        try:
            logged = datetime.strptime(refill.refill_date, _FMT)
        except ValueError:
            continue
        lo, hi = logged - timedelta(days=14), logged + timedelta(days=2)
        window = [p for p in series if lo <= p[0] <= hi]
        best: tuple[float, tuple[datetime, float], tuple[datetime, float]] | None = None
        for a, b in zip(window, window[1:]):
            step = b[1] - a[1]
            if best is None or step > best[0]:
                best = (step, a, b)
        if best is None or best[0] < 5:
            checks.append({"refill_date": refill.refill_date, "metered_l": refill.actual_volume_litres, "jump": None})
            continue
        _, before, after = best
        predicted = depth_to_litres(
            after[1], height_cm=height_cm, capacity_l=capacity_l, profile=profile
        ) - depth_to_litres(before[1], height_cm=height_cm, capacity_l=capacity_l, profile=profile)
        checks.append(
            {
                "refill_date": refill.refill_date,
                "metered_l": refill.actual_volume_litres,
                "jump_at": after[0].strftime(_FMT),
                "depth_before_cm": before[1],
                "depth_after_cm": after[1],
                "predicted_l": round(predicted, 1),
                "difference_l": round(predicted - float(refill.actual_volume_litres), 1),
            }
        )
    return checks


async def rebuild_history(
    sf: async_sessionmaker,
    svc: SettingsService,
    *,
    apply: bool = False,
) -> dict[str, Any]:
    base_ctx = await context_from_settings(svc)

    async with sf() as session:
        rows = (
            (await session.execute(select(Reading).order_by(asc(Reading.date), asc(Reading.id))))
            .scalars()
            .all()
        )
        refills = (await session.execute(select(ActualRefillCost))).scalars().all()

    updates: list[tuple[str, str, dict[str, Any]]] = []
    column_counts: dict[str, int] = {}
    refills_gained: list[str] = []
    refills_lost: list[str] = []
    suppression_gained = 0
    suppression_lost = 0
    litre_deltas: list[tuple[float, str, float, float]] = []
    skipped = 0

    trusted: tuple[datetime, float, float] | None = None  # date, litres, air gap
    newest: tuple[datetime, float, bool] | None = None  # date, air gap, suppressed

    for row in rows:
        if row.air_gap_cm is None or row.temperature is None:
            skipped += 1
            continue
        try:
            row_dt = datetime.strptime(row.date, _FMT)
        except ValueError:
            skipped += 1
            continue

        previous: PreviousReading | None = None
        if trusted is not None:
            newest_is_other = newest is not None and newest[0] != trusted[0]
            previous = PreviousReading(
                date=trusted[0],
                litres_remaining=trusted[1],
                air_gap_cm=trusted[2],
                most_recent_date=newest[0] if newest_is_other and newest else None,
                most_recent_air_gap_cm=newest[1] if newest_is_other and newest else None,
                most_recent_suppressed=bool(newest[2]) if newest_is_other and newest else False,
            )

        payload: dict[str, Any] = {
            "time": row.date,
            "id": row.id,
            "temperature_C": float(row.temperature),
            "depth_cm": float(row.air_gap_cm),
        }
        status = _base_status(row.raw_flags)
        if status is not None:
            payload["status"] = status
        ctx = dataclasses.replace(base_ctx, current_ppl=row.current_ppl or None)
        out = process(payload, ctx, previous=previous, log_status=False)

        new_values = {c: out[c] for c in (*_FLOAT_COLUMNS, *_TEXT_COLUMNS, *_INT_COLUMNS)}
        if previous is None:
            # The first row has nothing to compare against, so the replay
            # cannot judge its flags; keep what was stored (imported v1
            # history marks its first reading as a refill anchor).
            new_values["refill_detected"] = row.refill_detected
            new_values["leak_detected"] = row.leak_detected
        if new_values["raw_flags"] is not None:
            new_values["raw_flags"] = str(new_values["raw_flags"])
        diff = {c: v for c, v in new_values.items() if _changed(getattr(row, c), v, c)}
        if diff:
            updates.append((row.date, row.id, diff))
            for c in diff:
                column_counts[c] = column_counts.get(c, 0) + 1
            if "refill_detected" in diff:
                (refills_gained if diff["refill_detected"] == "y" else refills_lost).append(row.date)
            if "raw_flags" in diff:
                was, now = _is_suppressed(row.raw_flags), _is_suppressed(diff["raw_flags"])
                suppression_gained += int(now and not was)
                suppression_lost += int(was and not now)
            if "litres_remaining" in diff and row.litres_remaining is not None:
                litre_deltas.append(
                    (
                        float(diff["litres_remaining"]) - float(row.litres_remaining),
                        row.date,
                        float(row.litres_remaining),
                        float(diff["litres_remaining"]),
                    )
                )

        suppressed = _is_suppressed(new_values["raw_flags"])
        newest = (row_dt, float(row.air_gap_cm), suppressed)
        if not suppressed:
            trusted = (row_dt, float(out["litres_remaining"]), float(row.air_gap_cm))

    if apply and updates:
        async with sf() as session:
            by_key = {(d, i): diff for d, i, diff in updates}
            dates = sorted({d for d, _ in by_key})
            for start in range(0, len(dates), 500):
                chunk = dates[start : start + 500]
                stored = (
                    (await session.execute(select(Reading).where(Reading.date.in_(chunk))))
                    .scalars()
                    .all()
                )
                for row in stored:
                    diff = by_key.get((row.date, row.id))
                    if diff:
                        for column, value in diff.items():
                            setattr(row, column, value)
            await session.commit()
        logger.info("history rebuild applied to %d readings", len(updates))

    litre_deltas.sort(key=lambda t: abs(t[0]), reverse=True)
    return {
        "apply": apply,
        "profile": [list(p) for p in base_ctx.tank_profile],
        "capacity_l": base_ctx.effective_capacity_l,
        "rows_total": len(rows),
        "rows_skipped": skipped,
        "rows_changed": len(updates),
        "column_changes": column_counts,
        "refills_gained": refills_gained,
        "refills_lost": refills_lost,
        "noise_stamps_gained": suppression_gained,
        "noise_stamps_lost": suppression_lost,
        "largest_litre_changes": [
            {"date": d, "old_l": round(o, 1), "new_l": round(n, 1), "change_l": round(c, 1)}
            for c, d, o, n in litre_deltas[:10]
        ],
        "delivery_checks": _delivery_checks(
            list(rows),
            list(refills),
            height_cm=base_ctx.tank_height_cm,
            capacity_l=base_ctx.tank_capacity_l,
            profile=base_ctx.tank_profile,
        ),
    }
