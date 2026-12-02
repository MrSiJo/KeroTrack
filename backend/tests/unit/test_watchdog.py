"""Sensor watchdog: one alert when readings stop, one when they resume."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from sqlalchemy.ext.asyncio import async_sessionmaker

from kerotrack.models.reading import Reading
from kerotrack.notifier.watchdog import run_watchdog
from kerotrack.scheduler import jobs
from kerotrack.scheduler.service import _JOB_TO_SETTING

NOW = datetime(2026, 12, 2, 14, 10)


class FakeApprise:
    def __init__(self, sent: list[dict[str, Any]], ok: bool) -> None:
        self._sent = sent
        self._ok = ok

    def notify(self, *, body: str, title: str, body_format: Any) -> bool:
        self._sent.append({"title": title, "body": body})
        return self._ok


def _factory(sent: list[dict[str, Any]], ok: bool = True):
    return lambda urls: FakeApprise(sent, ok)


async def _reading(sf: async_sessionmaker, when: datetime, flags: str = "144") -> None:
    async with sf() as session:
        session.add(
            Reading(
                date=when.strftime("%Y-%m-%d %H:%M:%S"),
                id="probe",
                litres_remaining=300.0,
                air_gap_cm=100.0,
                raw_flags=flags,
            )
        )
        await session.commit()


async def _run(sf, svc, now, sent, ok=True):
    return await run_watchdog(
        sf=sf, settings_service=svc, now=now, apprise_factory=_factory(sent, ok)
    )


async def _with_urls(svc) -> None:
    await svc.set("notifications.apprise_urls", ["tgram://123456:testtoken/42"])


async def test_quiet_when_readings_are_recent(sf, seeded_settings) -> None:
    await _with_urls(seeded_settings)
    await _reading(sf, NOW - timedelta(minutes=25))
    sent: list[dict[str, Any]] = []
    summary = await _run(sf, seeded_settings, NOW, sent)
    assert summary["state"] == "ok"
    assert sent == []


async def test_alerts_once_when_silent(sf, seeded_settings) -> None:
    await _with_urls(seeded_settings)
    await _reading(sf, NOW - timedelta(minutes=95))
    sent: list[dict[str, Any]] = []
    first = await _run(sf, seeded_settings, NOW, sent)
    second = await _run(sf, seeded_settings, NOW + timedelta(minutes=10), sent)
    assert first["state"] == "silent" and first["sent"] is True
    assert second["state"] == "silent_alerted"
    assert len(sent) == 1
    assert sent[0]["title"] == "KeroTrack: no tank readings"
    assert "1 h 35 min ago" in sent[0]["body"]


async def test_noise_suppressed_reading_counts_as_heard(sf, seeded_settings) -> None:
    await _with_urls(seeded_settings)
    await _reading(sf, NOW - timedelta(minutes=20), flags="144:noise_suppressed")
    sent: list[dict[str, Any]] = []
    summary = await _run(sf, seeded_settings, NOW, sent)
    assert summary["state"] == "ok"


async def test_recovery_message_then_rearmed(sf, seeded_settings) -> None:
    await _with_urls(seeded_settings)
    await _reading(sf, NOW - timedelta(minutes=95))
    sent: list[dict[str, Any]] = []
    await _run(sf, seeded_settings, NOW, sent)
    await _reading(sf, NOW + timedelta(minutes=5))
    back = await _run(sf, seeded_settings, NOW + timedelta(minutes=10), sent)
    assert back["state"] == "recovered"
    assert sent[-1]["title"] == "KeroTrack: tank readings back"
    assert "gap of 1 h 40 min" in sent[-1]["body"]
    # A later outage alerts again.
    again = await _run(sf, seeded_settings, NOW + timedelta(minutes=200), sent)
    assert again["state"] == "silent" and len(sent) == 3


async def test_failed_send_retries_next_run(sf, seeded_settings) -> None:
    await _with_urls(seeded_settings)
    await _reading(sf, NOW - timedelta(minutes=95))
    sent: list[dict[str, Any]] = []
    failed = await _run(sf, seeded_settings, NOW, sent, ok=False)
    retried = await _run(sf, seeded_settings, NOW + timedelta(minutes=10), sent)
    assert failed["sent"] is False
    assert retried["state"] == "silent" and retried["sent"] is True


async def test_disabled_and_empty_cases(sf, seeded_settings) -> None:
    sent: list[dict[str, Any]] = []
    assert (await _run(sf, seeded_settings, NOW, sent))["state"] == "no_readings"
    await seeded_settings.set("alerts.sensor_silence_minutes", 0)
    assert (await _run(sf, seeded_settings, NOW, sent))["state"] == "disabled"
    assert sent == []


def test_watchdog_job_is_registered() -> None:
    assert "watchdog" in jobs.JOB_NAMES
    assert _JOB_TO_SETTING["watchdog"] == "schedule.watchdog_cron"
