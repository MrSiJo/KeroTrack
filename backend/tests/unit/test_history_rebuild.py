"""History rebuild: replays stored readings through the live ingest code."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest
from sqlalchemy import asc, select
from sqlalchemy.ext.asyncio import async_sessionmaker

from kerotrack.analysis.history_rebuild import rebuild_history
from kerotrack.models.reading import Reading
from kerotrack.models.refill import ActualRefillCost
from kerotrack.settings.service import SettingError

PROFILE = [[0, 0], [20, 95], [124, 1195], [137, 1250]]
T0 = datetime(2025, 4, 25, 8, 3)


async def _seed(sf: async_sessionmaker) -> None:
    """Straight line era rows: 20 cm depth, then a delivery to 124 cm that
    the old code suppressed as noise on both readings."""
    rows = [
        (T0, 117.0, 179.0, "128"),
        (T0 + timedelta(minutes=30), 117.0, 179.0, "128"),
        (T0 + timedelta(minutes=60), 13.0, 1109.0, "128:noise_suppressed"),
        (T0 + timedelta(minutes=90), 13.0, 1109.0, "128:noise_suppressed"),
        (T0 + timedelta(minutes=120), 13.0, 1109.0, "128:noise_suppressed"),
    ]
    async with sf() as session:
        for when, gap, litres, flags in rows:
            session.add(
                Reading(
                    date=when.strftime("%Y-%m-%d %H:%M:%S"),
                    id="probe",
                    temperature=12.0,
                    air_gap_cm=gap,
                    oil_depth_cm=137.0 - gap,
                    litres_remaining=litres,
                    refill_detected="n",
                    leak_detected="n",
                    raw_flags=flags,
                    current_ppl=60.0,
                )
            )
        session.add(ActualRefillCost(refill_date="2025-04-25 12:00:00", actual_volume_litres=1100.0))
        await session.commit()


async def _rows(sf):
    async with sf() as session:
        return (await session.execute(select(Reading).order_by(asc(Reading.date)))).scalars().all()


async def test_dry_run_reports_but_does_not_write(sf, seeded_settings) -> None:
    await _seed(sf)
    await seeded_settings.set("tank.profile", PROFILE)
    await seeded_settings.set("tank.capacity_l", 1250.0)
    report = await rebuild_history(sf, seeded_settings)
    assert report["apply"] is False
    assert report["rows_changed"] == 5
    assert report["refills_gained"] == ["2025-04-25 09:33:00"]
    rows = await _rows(sf)
    assert rows[0].litres_remaining == 179.0


async def test_apply_rewrites_litres_and_confirms_the_delivery(sf, seeded_settings) -> None:
    await _seed(sf)
    await seeded_settings.set("tank.profile", PROFILE)
    await seeded_settings.set("tank.capacity_l", 1250.0)
    report = await rebuild_history(sf, seeded_settings, apply=True)
    rows = await _rows(sf)
    # 20 cm depth is 95 L before thermal compensation (12 C vs 15 C reference).
    assert rows[0].litres_remaining == pytest.approx(95.2, abs=0.3)
    assert "noise_suppressed" in rows[2].raw_flags
    assert rows[3].refill_detected == "y"
    assert "noise_suppressed" not in rows[3].raw_flags
    assert "noise_suppressed" not in rows[4].raw_flags
    check = report["delivery_checks"][0]
    assert check["predicted_l"] == pytest.approx(1100.0, abs=0.5)


async def test_first_row_keeps_its_flags(sf, seeded_settings) -> None:
    async with sf() as session:
        session.add(
            Reading(
                date="2023-06-02 16:36:10",
                id="probe",
                temperature=12.3,
                air_gap_cm=1.0,
                litres_remaining=1225.0,
                refill_detected="y",
                leak_detected="n",
            )
        )
        await session.commit()
    report = await rebuild_history(sf, seeded_settings, apply=True)
    assert report["refills_lost"] == []
    assert (await _rows(sf))[0].refill_detected == "y"


async def test_profile_setting_is_validated(seeded_settings) -> None:
    with pytest.raises(SettingError):
        await seeded_settings.set("tank.profile", [[5, 0], [137, 1250]])
    await seeded_settings.set("tank.profile", PROFILE)
    assert await seeded_settings.get("tank.profile") == PROFILE
