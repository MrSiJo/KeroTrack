"""Thermal inputs for the shadow projection, using synthetic data."""

from datetime import date, timedelta

import httpx
import pytest
import respx

from kerotrack.ingest.nest import handle_nest_payload, load_nest_daily
from kerotrack.projection.thermal import temperatures, weather

START = date(2026, 12, 8)
WEEK = [START + timedelta(days=i) for i in range(7)]
URL = "https://api.open-meteo.com/v1/forecast"
SAMPLE = {"type": "thermal", "hour": "2026-12-08 00:00:00", "indoor": 20, "outdoor": 5}


async def test_hourly_samples_are_independent_and_daily_coverage_is_required(sf):
    assert await handle_nest_payload(
        {"date": START.isoformat(), "heating_hours": 2}, sf=sf
    )
    for hour in range(17):
        msg = {**SAMPLE, "hour": f"{START} {hour:02}:00:00"}
        assert await handle_nest_payload(msg, sf=sf)
    assert await handle_nest_payload({**SAMPLE, "indoor": 38, "outdoor": -13}, sf=sf)
    assert await temperatures(sf, START, WEEK[1]) == {}
    assert await handle_nest_payload({**SAMPLE, "hour": f"{START} 17:00:00"}, sf=sf)
    assert await temperatures(sf, START, WEEK[1]) == {START: (21, 4)}
    assert await temperatures(sf, WEEK[1], WEEK[2]) == {}
    assert await temperatures(sf, START - timedelta(days=1), START) == {}
    assert await load_nest_daily(sf, START.isoformat()) == {START.isoformat(): 2}


@pytest.mark.parametrize(
    "bad",
    [
        {"hour": "2026-02-30 10:00:00"},
        {"hour": "2026-12-08 01:15:00"},
        {"hour": "2026-12-08 3:00:00"},
        {"hour": None},
        {"outdoor": False},
        {"indoor": None},
        {"outdoor": -100},
        {"indoor": 98},
        {"indoor": "NaN"},
    ],
)
async def test_bad_thermal_payload_cannot_affect_heating(sf, bad):
    raw = {**SAMPLE, **bad, "date": START.isoformat(), "heating_hours": 2}
    assert not await handle_nest_payload(raw, sf=sf)
    assert not await load_nest_daily(sf, START.isoformat())


@respx.mock
async def test_weather_requests_dated_local_week():
    data = {"time": list(map(str, WEEK)), "temperature_2m_mean": list(range(7))}
    route = respx.get(URL).respond(json={"daily": data})
    assert await weather(START, 50, -2) == dict(zip(WEEK, range(7)))
    params = route.calls[0].request.url.params
    assert params["timezone"] == "Europe/London"
    assert params["start_date"] == str(START)
    assert params["end_date"] == str(WEEK[-1])
    assert params["models"] == "ecmwf_ifs025"


@respx.mock
async def test_weather_fails_closed_on_timeout_and_bad_data():
    route = respx.get(URL).mock(side_effect=httpx.ReadTimeout("timeout"))
    assert await weather(START, 50, -2) == {}
    for values in ([None] * 7, [999] * 7, [5] * 6, [False] * 7):
        route.respond(
            json={
                "daily": {"time": list(map(str, WEEK)), "temperature_2m_mean": values}
            }
        )
        assert await weather(START, 50, -2) == {}
    route.respond(
        json={"daily": {"time": ["2026-12-01"] * 7, "temperature_2m_mean": [5] * 7}}
    )
    assert await weather(START, 50, -2) == {}
    route.respond(status_code=503)
    assert await weather(START, 50, -2) == {}
