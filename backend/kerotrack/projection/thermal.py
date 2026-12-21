"""Daily temperatures for the shadow projection."""

import asyncio
import logging
from datetime import date, timedelta

import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker

from kerotrack.models.thermal import ThermalSample

logger = logging.getLogger(__name__)


async def temperatures(
    sf: async_sessionmaker, start: date, end: date
) -> dict[date, tuple[float, float]]:
    """Average observed indoor/outdoor pairs on well-covered days in [start, end)."""
    day = func.substr(ThermalSample.hour, 1, 10)
    stmt = (
        select(day, func.avg(ThermalSample.indoor), func.avg(ThermalSample.outdoor))
        .where(
            ThermalSample.hour >= start.isoformat(),
            ThermalSample.hour < end.isoformat(),
        )
        .group_by(day)
        .having(func.count() >= 18)
    )
    async with sf() as session:
        return {
            date.fromisoformat(key): (indoor, outdoor)
            for key, indoor, outdoor in await session.execute(stmt)
        }


async def weather(start: date, latitude: float, longitude: float) -> dict[date, float]:
    """A complete week of forecast daily means, or no data for fallback."""
    if not -90 <= latitude <= 90 or not -180 <= longitude <= 180:
        return {}
    days = [start + timedelta(days=i) for i in range(7)]
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "models": "ecmwf_ifs025",
        "daily": "temperature_2m_mean",
        "timezone": "Europe/London",
        "start_date": start.isoformat(),
        "end_date": days[-1].isoformat(),
    }
    try:
        async with asyncio.timeout(10), httpx.AsyncClient(timeout=6) as client:
            response = await client.get(
                "https://api.open-meteo.com/v1/forecast", params=params
            )
            response.raise_for_status()
            daily = response.json()["daily"]
        values = daily["temperature_2m_mean"]
        if (
            daily["time"] != [day.isoformat() for day in days]
            or not isinstance(values, list)
            or len(values) != len(days)
            or any(type(v) not in (int, float) or not -60 <= v <= 60 for v in values)
        ):
            raise ValueError("incomplete or invalid weather")
        return dict(zip(days, values, strict=True))
    except (httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError) as exc:
        logger.warning("Hybrid weather unavailable (%s)", type(exc).__name__)
        return {}
