"""Sensor watchdog: alert when tank readings stop arriving, and when they resume.

Runs on `schedule.watchdog_cron`. "Last heard" is the newest `readings` row,
trusted or noise suppressed: a noisy reading still proves the sensor and the
receiver are alive. One alert per outage; the state row stops a restart from
sending it again, and a failed send is retried on the next run.
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import async_sessionmaker

from kerotrack.clock import local_now
from kerotrack.models.reading import Reading
from kerotrack.models.watchdog_state import WatchdogState
from kerotrack.notifier.send import send
from kerotrack.settings.service import SettingsService

logger = logging.getLogger(__name__)

_FMT = "%Y-%m-%d %H:%M:%S"


def _duration(minutes: float) -> str:
    minutes = int(round(minutes))
    if minutes < 60:
        return f"{minutes} min"
    hours, mins = divmod(minutes, 60)
    if hours < 48:
        return f"{hours} h {mins} min" if mins else f"{hours} h"
    days, hours = divmod(hours, 24)
    return f"{days} days {hours} h"


async def run_watchdog(
    *,
    sf: async_sessionmaker,
    settings_service: SettingsService,
    now: datetime | None = None,
    apprise_factory: Any = None,
) -> dict[str, Any]:
    svc = settings_service
    threshold = int(await svc.get("alerts.sensor_silence_minutes") or 0)
    if threshold <= 0:
        return {"state": "disabled", "sent": False}

    now_naive = (now or local_now()).replace(tzinfo=None)

    async with sf() as session:
        newest = (
            await session.execute(select(Reading.date).order_by(desc(Reading.date)).limit(1))
        ).scalar_one_or_none()
        state = await session.get(WatchdogState, 1)

    if newest is None:
        return {"state": "no_readings", "sent": False}
    try:
        last_heard = datetime.strptime(newest, _FMT)
    except ValueError:
        logger.warning("watchdog: unparseable newest reading date %r", newest)
        return {"state": "unknown", "sent": False}

    silent_min = max(0.0, (now_naive - last_heard).total_seconds() / 60.0)
    alerted = state is not None and state.alerted_at is not None
    urls = list(await svc.get("notifications.apprise_urls") or [])
    summary: dict[str, Any] = {
        "last_heard_at": newest,
        "silent_minutes": round(silent_min, 1),
        "threshold_minutes": threshold,
        "sent": False,
    }

    if silent_min > threshold and not alerted:
        summary["state"] = "silent"
        body = "\n".join(
            [
                f"**Last reading:** {last_heard:%a %d %b %H:%M} ({_duration(silent_min)} ago)",
                "Check the 433 MHz receiver and the tank sensor.",
            ]
        )
        sent = False
        try:
            sent = await send(
                urls, "KeroTrack: no tank readings", body, apprise_factory=apprise_factory
            )
        except Exception:  # noqa: BLE001
            logger.exception("watchdog: alert send failed")
        if sent:
            await _save(sf, alerted_at=now_naive.strftime(_FMT), last_heard_at=newest)
            logger.warning("watchdog: no readings for %.0f min, alert sent", silent_min)
        summary["sent"] = sent
        return summary

    if alerted and state is not None and silent_min <= threshold:
        summary["state"] = "recovered"
        gap_text = ""
        try:
            before = datetime.strptime(state.last_heard_at or "", _FMT)
            gap_text = f" after a gap of {_duration((last_heard - before).total_seconds() / 60.0)}"
        except ValueError:
            pass
        body = f"Readings resumed at {last_heard:%H:%M}{gap_text}."
        sent = False
        try:
            sent = await send(
                urls, "KeroTrack: tank readings back", body, apprise_factory=apprise_factory
            )
        except Exception:  # noqa: BLE001
            logger.exception("watchdog: recovery send failed")
        # Clear the alert even if the recovery message failed: readings are
        # flowing, and a stuck flag would suppress the next outage's alert.
        await _save(sf, alerted_at=None, last_heard_at=newest)
        summary["sent"] = sent
        return summary

    summary["state"] = "silent_alerted" if alerted else "ok"
    return summary


async def _save(sf: async_sessionmaker, *, alerted_at: str | None, last_heard_at: str) -> None:
    async with sf() as session:
        row = await session.get(WatchdogState, 1)
        if row is None:
            session.add(WatchdogState(id=1, alerted_at=alerted_at, last_heard_at=last_heard_at))
        else:
            row.alerted_at = alerted_at
            row.last_heard_at = last_heard_at
        await session.commit()
