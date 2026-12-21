"""Shadow projection. All inputs are local calendar days, with levels at midnight."""

from dataclasses import dataclass
from datetime import date, timedelta
from math import isfinite
from statistics import fmean

DAY = timedelta(days=1)
WEEK = 7
BLEND_END = 30
INTERNAL_GAINS_C = 4.0  # balance point relative to observed indoor temperature


@dataclass(frozen=True, slots=True)
class HybridResult:
    series: list[tuple[date, float]]
    mode: str
    reason: str | None
    diagnostics: dict[str, float | int]


def _oil_fit(
    levels: dict[date, float], hours: dict[date, float], hw: dict[int, float]
) -> tuple[int, float, float]:
    """Aggregate contiguous stretches. Short stretches amplify sensor jitter.

    Sum signed changes so intermediate rises cancel out. Only the endpoint
    levels matter within a stretch, and no delta spans a missing boundary.
    """
    days = 0
    demand = heating = 0.0
    block: list[date] = []
    for d in sorted(hours):
        if d not in levels or d + DAY not in levels:
            continue
        if not (isfinite(levels[d]) and isfinite(levels[d + DAY])):
            continue
        if block and block[-1] + DAY != d:
            block.clear()
        block.append(d)
        if len(block) < WEEK:
            continue
        # Include the first week once, then each additional day once.
        portion = block if len(block) == WEEK else [d]
        days += len(portion)
        demand += sum(hours[x] for x in portion)
        heating += (
            levels[portion[0]]
            - levels[d + DAY]
            - sum(hw.get(x.weekday(), 0.0) for x in portion)
        )
    return days, demand, heating


def fit_and_project(
    *,
    start: date,
    normal: list[tuple[date, float]],
    hw: dict[int, float],
    levels: dict[date, float],
    nest: dict[date, float],
    temperatures: dict[date, tuple[float, float]],
    forecast: dict[date, float],
    seasonal_rate: float | None,
) -> HybridResult:
    """Project daily from the normal starting point without changing advice.

    The caller cuts history at installation and omits unsettled level boundaries.
    Nest hours represent calls for heat. The fitted rate is per demand hour.
    """
    diagnostics: dict[str, float | int] = {}

    def fallback(reason: str) -> HybridResult:
        return HybridResult(normal.copy(), "fallback", reason, diagnostics)

    hours = {d: h for d, h in nest.items() if d < start and 0 <= h <= 24}
    days, demand, heating = _oil_fit(levels, hours, hw)
    diagnostics.update(oil_days=days, demand_hours=demand)
    if days < WEEK or demand < 3 or heating <= 0:
        return fallback("Waiting for a settled week of oil use and Nest heating.")
    rate = heating / demand
    if not isfinite(rate) or rate > 5:
        return fallback("Oil use per heating hour is outside the expected range.")
    diagnostics["litres_per_demand_hour"] = rate

    recent = [h for d, h in hours.items() if (start - d).days <= 14]
    if len(recent) < WEEK:
        return fallback("Waiting for recent Nest heating hours.")
    recent_heat = fmean(recent) * rate
    observed = {
        d: (inside, outside)
        for d, (inside, outside) in temperatures.items()
        if d < start and 0 <= inside <= 40 and -50 <= outside <= 50
    }
    indoor = [v[0] for d, v in observed.items() if (start - d).days <= WEEK]
    paired = sorted(hours.keys() & observed.keys())
    diagnostics["temperature_days"] = len(paired)
    if len(indoor) < 3 or len(paired) < WEEK:
        return fallback("Waiting for recent indoor and outdoor temperatures.")

    def degree_days(inside: float, outside: float) -> float:
        return max(0.0, inside - outside - INTERNAL_GAINS_C)

    total = sum(degree_days(*observed[d]) for d in paired)
    if total < WEEK:
        return fallback("Too few heating degree days to estimate demand.")
    paired_hours = sum(hours[d] for d in paired)
    if paired_hours < 3:
        return fallback("Waiting for heating demand on days with temperatures.")
    sensitivity = paired_hours / total
    target = fmean(indoor)
    diagnostics.update(indoor_c=target, hours_per_degree_day=sensitivity)
    week = [start + i * DAY for i in range(WEEK)]
    if any(d not in forecast or not -50 <= forecast[d] <= 50 for d in week):
        return fallback("Seven-day weather forecast unavailable.")

    scale = 1.0
    if seasonal_rate and isfinite(seasonal_rate) and seasonal_rate > 0:
        # Protect the long horizon from extreme ratios during early calibration.
        scale = min(2.0, max(0.5, rate / seasonal_rate))
    diagnostics.update(seasonal_scale=scale, recent_heating_l_per_day=recent_heat)
    series = normal[:1]
    for i, ((d, before), (end, after)) in enumerate(zip(normal, normal[1:])):
        water = hw.get(d.weekday(), 0.0)
        if i < WEEK:
            predicted_hours = min(24.0, sensitivity * degree_days(target, forecast[d]))
            heat = rate * predicted_hours
        else:
            seasonal = max(0.0, before - after - water) * scale
            weight = min(1.0, (i + 1 - WEEK) / (BLEND_END - WEEK))
            heat = recent_heat * (1 - weight) + seasonal * weight
        series.append((end, series[-1][1] - water - heat))
    return HybridResult(series, "weather", None, diagnostics)
