import json
from datetime import date, timedelta

import pytest

from kerotrack.projection.hybrid import fit_and_project


def day(i):
    return date(2026, 12, 14) + timedelta(days=i)


@pytest.fixture
def data():
    # Daily hot water = 1 L, metered heating = 2 L / 4 demand hours.
    return dict(
        start=day(0),
        normal=[(day(i), 500 - 7 * i) for i in range(91)],
        hw=dict.fromkeys(range(7), 1),
        levels={day(i): 500 - 3 * i for i in range(-21, 1)},
        nest={day(i): 4 for i in range(-21, 0)},
        temperatures={day(i): (20, 8) for i in range(-21, 0)},
        forecast={day(i): 12 for i in range(7)},
        seasonal_rate=1,
    )


def test_horizons_and_diagnostics(data):
    result = fit_and_project(**data)
    assert result.mode == "weather" and result.reason is None
    json.dumps(result.diagnostics, allow_nan=False)
    assert result.series[0] == (day(0), 500)
    assert result.series[7] == (day(7), 486)
    draws = [a - b for (_, a), (_, b) in zip(result.series, result.series[1:])]
    assert 3 <= draws[7] < draws[28] <= 4
    assert draws[30:] == pytest.approx([4] * 60)
    assert data["normal"][-1][1] == -130


def test_no_lookahead_or_bridging_gaps(data):
    original = fit_and_project(**data)
    data["levels"].pop(day(-10))
    for i in range(-21, -10):
        data["levels"][day(i)] -= 320
    data["levels"][day(1)] = 900
    data["nest"][day(0)] = 20
    data["temperatures"][day(0)] = (30, -20)
    assert fit_and_project(**data).series == original.series


@pytest.mark.parametrize("key", ["levels", "nest", "temperatures", "forecast"])
def test_missing_inputs_fall_back_explicitly(data, key):
    data[key] = {}
    result = fit_and_project(**data)
    assert result.mode == "fallback" and result.reason
    assert result.series == data["normal"]


def test_stale_indoor_readings(data):
    for i in range(-7, 0):
        data["temperatures"].pop(day(i))
    assert fit_and_project(**data).mode == "fallback"


def test_demand_not_measured_on_temperature_days(data):
    for i in range(-7, 0):
        data["nest"][day(i)] = 0
    data["temperatures"] = {day(i): (20, 8) for i in range(-7, 0)}
    assert fit_and_project(**data).mode == "fallback"


def test_short_fragments_are_not_combined_into_a_week(data):
    for i in (-16, -11, -6):
        data["levels"].pop(day(i))
    assert fit_and_project(**data).mode == "fallback"


def test_extreme_seasonal_ratio_is_bounded(data):
    data["seasonal_rate"] = 0.001
    result = fit_and_project(**data)
    assert result.series[30][1] - result.series[31][1] == pytest.approx(13)


def test_extreme_weather_and_missing_seasonal_rate(data):
    data["seasonal_rate"] = None
    data["forecast"][day(0)] = 25
    data["forecast"][day(1)] = -40
    result = fit_and_project(**data)
    assert result.series[1][1] == 499
    assert result.series[2][1] == 486  # 24 hours maximum plus hot water
    assert result.series[30][1] - result.series[31][1] == pytest.approx(7)
    data["forecast"][day(1)] = float("nan")
    assert fit_and_project(**data).mode == "fallback"


def test_variable_schedule_and_warm_weather(data):
    data["hw"] = {0: 7}
    data["forecast"] = {day(i): 22 for i in range(7)}
    result = fit_and_project(**data)
    assert all(level == 493 for _, level in result.series[1:8])
    assert result.series[35][1] - result.series[36][1] == pytest.approx(7)
