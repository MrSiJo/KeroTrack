"""Depth to litres profile and confirmed refill detection."""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from kerotrack.ingest.recalc import (
    NOISE_SUPPRESSED_SENTINEL,
    PreviousReading,
    RecalcContext,
    calculate_compensated_volume,
    depth_to_litres,
    max_litres_per_cm,
    parse_profile,
    process,
)

R1225 = ((0.0, 0.0), (20.0, 95.0), (124.0, 1195.0), (137.0, 1250.0))


def _ctx(**overrides) -> RecalcContext:
    base = dict(
        tank_capacity_l=1250.0,
        tank_height_cm=137.0,
        reference_temperature=15.0,
        thermal_expansion_coefficient=0.0,
        hdd_base_temperature=15.5,
        refill_threshold_l=100.0,
        leak_threshold_l=100.0,
        leak_rate_per_day_l=10.0,
        current_ppl=90.0,
        tank_profile=R1225,
    )
    base.update(overrides)
    return RecalcContext(**base)


def _payload(when: datetime, air_gap: float, temp: float = 10.0) -> dict:
    return {
        "time": when.strftime("%Y-%m-%d %H:%M:%S"),
        "id": 5434428,
        "model": "Oil-SonicSmart",
        "depth_cm": air_gap,
        "temperature_C": temp,
        "status": 144,
    }


# ------------------------------------------------------------ parse_profile


def test_parse_profile_empty_means_none() -> None:
    assert parse_profile([]) == ()
    assert parse_profile(None) == ()


def test_parse_profile_accepts_valid_points() -> None:
    assert parse_profile([[0, 0], [20, 95], [137, 1250]]) == (
        (0.0, 0.0),
        (20.0, 95.0),
        (137.0, 1250.0),
    )


@pytest.mark.parametrize(
    "bad",
    [
        [[0, 0]],
        [[5, 0], [137, 1250]],
        [[0, 0], [20, 95], [20, 120]],
        [[0, 0], [20, 95], [40, 90]],
        [[0, 0], ["x", 5]],
        [[0, 0], [1, 2, 3]],
        "nope",
    ],
)
def test_parse_profile_rejects_bad_shapes(bad) -> None:
    with pytest.raises(ValueError):
        parse_profile(bad)


# ---------------------------------------------------------- depth_to_litres


def test_no_profile_keeps_straight_line() -> None:
    assert depth_to_litres(68.5, height_cm=137.0, capacity_l=1225.0) == pytest.approx(612.5)


@pytest.mark.parametrize(
    ("depth", "litres"),
    [(0, 0), (10, 47.5), (20, 95), (35, 95 + 15 * 1100 / 104), (124, 1195), (137, 1250)],
)
def test_profile_interpolates(depth, litres) -> None:
    got = depth_to_litres(depth, height_cm=137.0, capacity_l=1250.0, profile=R1225)
    assert got == pytest.approx(litres)


def test_profile_clamps_outside_range() -> None:
    assert depth_to_litres(-3, height_cm=137, capacity_l=1250, profile=R1225) == 0.0
    assert depth_to_litres(140, height_cm=137, capacity_l=1250, profile=R1225) == 1250.0


def test_profile_matches_the_three_metered_deliveries() -> None:
    def v(depth: float) -> float:
        return depth_to_litres(depth, height_cm=137, capacity_l=1250, profile=R1225)

    assert v(76) - v(27) == pytest.approx(500, abs=20)
    assert v(124) - v(20) == pytest.approx(1100, abs=1)
    assert v(137) - v(35) == pytest.approx(996, abs=1)


def test_max_litres_per_cm_uses_steepest_segment() -> None:
    assert max_litres_per_cm(height_cm=137, capacity_l=1250, profile=R1225) == pytest.approx(
        1100 / 104
    )
    assert max_litres_per_cm(height_cm=137, capacity_l=1225) == pytest.approx(1225 / 137)


def test_compensated_volume_caps_at_profile_brim() -> None:
    got = calculate_compensated_volume(
        0.0,
        0.0,
        height_cm=137,
        capacity_l=1225,
        reference_temperature=15,
        thermal_expansion_coefficient=0.0008,
        profile=R1225,
    )
    assert got == 1250.0


# ------------------------------------------------------------------ process


def test_process_uses_profile_for_level_and_capacity() -> None:
    out = process(_payload(datetime(2026, 12, 2, 12, 45), 102.0), _ctx())
    assert out["litres_remaining"] == pytest.approx(253.7, abs=0.1)
    assert out["litres_to_order"] == pytest.approx(996.3, abs=0.1)
    assert out["percentage_remaining"] == pytest.approx(20.3, abs=0.1)


def test_fast_rise_first_reading_is_still_suppressed() -> None:
    t0 = datetime(2025, 4, 25, 9, 33)
    prev = PreviousReading(date=t0, litres_remaining=95.0, air_gap_cm=117.0)
    out = process(_payload(t0 + timedelta(minutes=30), 13.0), _ctx(), previous=prev)
    assert NOISE_SUPPRESSED_SENTINEL in str(out["raw_flags"])
    assert out["refill_detected"] == "n"


def test_fast_rise_confirmed_by_next_reading_is_a_refill() -> None:
    t0 = datetime(2025, 4, 25, 9, 33)
    prev = PreviousReading(
        date=t0,
        litres_remaining=95.0,
        air_gap_cm=117.0,
        most_recent_date=t0 + timedelta(minutes=30),
        most_recent_air_gap_cm=13.0,
        most_recent_suppressed=True,
    )
    out = process(_payload(t0 + timedelta(minutes=60), 13.0), _ctx(), previous=prev)
    assert NOISE_SUPPRESSED_SENTINEL not in str(out["raw_flags"])
    assert out["refill_detected"] == "y"


def test_small_ghost_plateau_is_not_confirmed() -> None:
    # A 7 cm multipath jump (about 70 L) holding for two readings stays noise.
    t0 = datetime(2026, 6, 21, 12, 0)
    prev = PreviousReading(
        date=t0,
        litres_remaining=500.0,
        air_gap_cm=80.0,
        most_recent_date=t0 + timedelta(minutes=30),
        most_recent_air_gap_cm=73.0,
        most_recent_suppressed=True,
    )
    out = process(_payload(t0 + timedelta(minutes=60), 73.0, temp=22.0), _ctx(), previous=prev)
    assert NOISE_SUPPRESSED_SENTINEL in str(out["raw_flags"])
    assert out["refill_detected"] == "n"


def test_confirmation_needs_the_same_level() -> None:
    t0 = datetime(2025, 4, 25, 9, 33)
    prev = PreviousReading(
        date=t0,
        litres_remaining=95.0,
        air_gap_cm=117.0,
        most_recent_date=t0 + timedelta(minutes=30),
        most_recent_air_gap_cm=13.0,
        most_recent_suppressed=True,
    )
    out = process(_payload(t0 + timedelta(minutes=60), 40.0), _ctx(), previous=prev)
    assert NOISE_SUPPRESSED_SENTINEL in str(out["raw_flags"])
