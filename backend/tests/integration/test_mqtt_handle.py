"""End-to-end ingest pipeline test (without a real broker)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

from kerotrack.ingest.mqtt import handle_payload
from kerotrack.models.raw_capture import RawCapture
from kerotrack.models.reading import Reading
from kerotrack.publish.mqtt_publisher import MqttPublisher
from kerotrack.pubsub.bus import PubSubBus


FIXTURES = json.loads(
    (Path(__file__).resolve().parents[1] / "fixtures" / "watchman_sonic_payloads.json").read_text()
)


class _RecorderClient:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str, bool]] = []

    async def publish(self, topic: str, payload: str, *, qos: int = 0, retain: bool = False) -> Any:
        self.calls.append((topic, payload, retain))


pytestmark = pytest.mark.asyncio


async def test_handle_payload_persists_and_publishes(
    sf: async_sessionmaker, seeded_settings,
) -> None:
    rec = _RecorderClient()
    pub = MqttPublisher(client=rec)
    bus = PubSubBus()
    sub = bus.subscribe("reading")

    processed = await handle_payload(
        FIXTURES["canonical"],
        sf=sf,
        settings_service=seeded_settings,
        publisher=pub,
        pubsub=bus,
    )

    # Persisted exactly one row.
    async with sf() as session:
        rows = (await session.execute(select(Reading))).scalars().all()
    assert len(rows) == 1
    row = rows[0]
    assert row.date == processed["date"]
    assert row.id == str(processed["id"])
    assert row.cost_to_fill == processed["cost_to_fill"]

    # Published to oiltank/level.
    assert rec.calls and rec.calls[0][0] == "oiltank/level"
    body = json.loads(rec.calls[0][1])
    assert body["litres_remaining"] == processed["litres_remaining"]

    # Pubsub fanned out.
    channel, payload = await sub.get()
    assert channel == "reading"
    assert payload["id"] == processed["id"]


async def test_handle_payload_archives_raw_alongside_reading(
    sf: async_sessionmaker, seeded_settings,
) -> None:
    rec = _RecorderClient()
    pub = MqttPublisher(client=rec)
    bus = PubSubBus()

    processed = await handle_payload(
        FIXTURES["canonical"],
        sf=sf,
        settings_service=seeded_settings,
        publisher=pub,
        pubsub=bus,
        topic="home/OMG/433toMQTT/Oil",
    )

    async with sf() as session:
        caps = (await session.execute(select(RawCapture))).scalars().all()
    assert len(caps) == 1
    cap = caps[0]
    # Extracted diagnostics come from the raw payload; sensor_time links
    # back to the reading row.
    assert cap.topic == "home/OMG/433toMQTT/Oil"
    assert cap.sensor_time == processed["date"]
    assert cap.rssi == FIXTURES["canonical"]["rssi"]
    assert cap.status == FIXTURES["canonical"]["status"]
    assert json.loads(cap.raw_json)["depth_cm"] == FIXTURES["canonical"]["depth_cm"]


async def test_capture_failure_does_not_break_reading(
    sf: async_sessionmaker, seeded_settings, monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A raw-capture failure must never lose the reading or block publish."""
    import kerotrack.ingest.mqtt as mqtt_mod

    async def _boom(*args, **kwargs):
        raise RuntimeError("disk full")

    monkeypatch.setattr(mqtt_mod, "persist_raw_capture", _boom)

    rec = _RecorderClient()
    pub = MqttPublisher(client=rec)
    bus = PubSubBus()

    processed = await handle_payload(
        FIXTURES["canonical"],
        sf=sf, settings_service=seeded_settings, publisher=pub, pubsub=bus,
    )

    # Reading still persisted despite the capture blowing up.
    async with sf() as session:
        rows = (await session.execute(select(Reading))).scalars().all()
    assert len(rows) == 1
    assert rows[0].date == processed["date"]
    # And the level was still published.
    assert rec.calls and rec.calls[0][0] == "oiltank/level"


async def test_handle_payload_idempotent_on_duplicate(
    sf: async_sessionmaker, seeded_settings,
) -> None:
    rec = _RecorderClient()
    pub = MqttPublisher(client=rec)
    bus = PubSubBus()
    await handle_payload(
        FIXTURES["canonical"],
        sf=sf, settings_service=seeded_settings, publisher=pub, pubsub=bus,
    )
    await handle_payload(
        FIXTURES["canonical"],
        sf=sf, settings_service=seeded_settings, publisher=pub, pubsub=bus,
    )
    async with sf() as session:
        count = len((await session.execute(select(Reading.date))).all())
    assert count == 1


async def test_handle_payload_uses_previous_reading(
    sf: async_sessionmaker, seeded_settings,
) -> None:
    rec = _RecorderClient()
    pub = MqttPublisher(client=rec)
    bus = PubSubBus()

    await handle_payload(
        FIXTURES["canonical"],
        sf=sf, settings_service=seeded_settings, publisher=pub, pubsub=bus,
    )
    second = await handle_payload(
        FIXTURES["warm_with_history"],
        sf=sf, settings_service=seeded_settings, publisher=pub, pubsub=bus,
    )

    assert second["litres_used_since_last"] >= 0
    # Air gap grew → previous level was higher → some litres used (or 0 if cooler).
    assert "refill_detected" in second


async def test_display_smooths_level_only_and_preserves_raw_detection_baseline(
    sf: async_sessionmaker,
    seeded_settings,
) -> None:
    # A 1 cm drop crosses this threshold only on the raw signal.
    await seeded_settings.set("detection.leak_threshold_l", 7)
    rec = _RecorderClient()
    bus = PubSubBus()
    sub = bus.subscribe("reading")
    kwargs = dict(
        sf=sf,
        settings_service=seeded_settings,
        publisher=MqttPublisher(client=rec),
        pubsub=bus,
    )
    first = await handle_payload(FIXTURES["canonical"], **kwargs)
    await sub.get()
    sample = dict(FIXTURES["canonical"], time="2026-04-25 15:03:00", depth_cm=51)
    second = await handle_payload(sample, **kwargs)
    display = json.loads(rec.calls[-1][1])
    stable = round((first["litres_remaining"] + second["litres_remaining"]) / 2, 1)
    assert stable != second["litres_remaining"]
    assert first["litres_remaining"] - stable < 7
    assert display["leak_detected"] == "y"
    assert display["litres_remaining"] == stable
    assert display["raw_litres_remaining"] == second["litres_remaining"]
    assert display["raw_percentage_remaining"] == second["percentage_remaining"]
    assert display["percentage_remaining"] != second["percentage_remaining"]
    for key in ("id", "raw_flags", "refill_detected", "leak_detected"):
        assert display[key] == second[key]
    _, event = await sub.get()
    assert event["litres_remaining"] == second["litres_remaining"]
    assert event["stable_litres_remaining"] == stable
    assert event["stable_percentage_remaining"] == display["percentage_remaining"]
    async with sf() as session:
        stored = await session.get(Reading, (second["date"], str(second["id"])))
        assert stored.litres_remaining == second["litres_remaining"]
    third = await handle_payload(dict(sample, time="2026-04-25 15:33:00"), **kwargs)
    assert third["litres_used_since_last"] == 0
    assert third["leak_detected"] == "n"
    refill = await handle_payload(
        dict(sample, time="2026-04-25 17:33:00", depth_cm=10), **kwargs
    )
    assert refill["refill_detected"] == "y"
    assert (
        json.loads(rec.calls[-1][1])["litres_remaining"] == refill["litres_remaining"]
    )


async def test_display_keeps_last_trusted_timestamp_on_noise_or_delayed_packets(
    sf: async_sessionmaker,
    seeded_settings,
) -> None:
    rec = _RecorderClient()
    bus = PubSubBus()
    sub = bus.subscribe("reading")
    kwargs = dict(
        sf=sf,
        settings_service=seeded_settings,
        publisher=MqttPublisher(client=rec),
        pubsub=bus,
    )
    sample = FIXTURES["canonical"]
    first = await handle_payload(sample, **kwargs)
    await sub.get()
    noise = await handle_payload(
        dict(sample, time="2026-04-25 15:03:00", depth_cm=90), **kwargs
    )
    assert "noise_suppressed" in noise["raw_flags"]
    _, event = await sub.get()
    assert event["stable_litres_remaining"] is None
    assert event["date"] == noise["date"]
    assert json.loads(rec.calls[-1][1])["date"] == first["date"]
    await handle_payload(dict(sample, time="2026-04-25 14:03:00"), **kwargs)
    assert json.loads(rec.calls[-1][1])["date"] == first["date"]


async def test_refresh_publishes_trusted_flags_and_skips_empty_history(
    sf: async_sessionmaker,
) -> None:
    from kerotrack.ingest.mqtt import publish_latest_level

    rec = _RecorderClient()
    pub = MqttPublisher(client=rec)
    assert await publish_latest_level(sf, pub, 1000) is None
    assert not rec.calls
    async with sf() as session:
        for hour, level, refill, leak in [
            (1, 350, "n", "n"),
            (2, 900, "y", "n"),
            (3, 800, "n", "y"),
        ]:
            session.add(
                Reading(
                    date=f"2026-04-25 0{hour}:00:00",
                    id="probe",
                    litres_remaining=level,
                    percentage_remaining=level / 10,
                    refill_detected=refill,
                    leak_detected=leak,
                )
            )
            await session.commit()
            await publish_latest_level(sf, pub, 1000)
    refill, leak = [json.loads(c[1]) for c in rec.calls[-2:]]
    assert refill["litres_remaining"] == 900 and refill["refill_detected"] == "y"
    assert leak["litres_remaining"] == 850 and leak["leak_detected"] == "y"
    assert leak["raw_litres_remaining"] == 800
