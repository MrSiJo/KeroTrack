"""Canonical setting catalogue.

Every runtime-tunable value lives here. Keys not in this catalogue cannot be
written via the API (the catalogue is closed). Each entry carries the type used
for serialisation and form rendering, the group used for UI accordions, the
default used by the idempotent seed, and a flag for secrets so they can be
redacted on read and in the audit log.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

ValueType = Literal["string", "int", "float", "bool", "cron", "json", "secret"]
GroupName = Literal[
    "tank",
    "boiler",
    "mqtt",
    "analysis",
    "detection",
    "prices",
    "notifications",
    "schedule",
    "web",
    "alerts",
    "currency",
    "buying",
    "projection",
]


@dataclass(frozen=True, slots=True)
class SettingDef:
    """Catalogue entry for a single setting."""

    key: str
    value_type: ValueType
    group: GroupName
    label: str
    default: Any
    description: str = ""
    is_secret: bool = False
    requires_restart: bool = False
    min_value: float | None = None
    max_value: float | None = None
    step: float | None = None


def _entries() -> list[SettingDef]:
    e: list[SettingDef] = []

    # tank ---------------------------------------------------------------
    e += [
        SettingDef("tank.capacity_l", "float", "tank", "Tank capacity (L)", 1225.0),
        SettingDef("tank.length_cm", "float", "tank", "Tank length (cm)", 178.5),
        SettingDef("tank.width_cm", "float", "tank", "Tank width (cm)", 75.0),
        SettingDef("tank.height_cm", "float", "tank", "Tank height (cm)", 137.0),
        SettingDef(
            "tank.thermal_coefficient",
            "float",
            "tank",
            "Thermal coefficient",
            0.0007,
        ),
        SettingDef(
            "tank.profile",
            "json",
            "tank",
            "Depth to litres profile",
            [],
            description=(
                "Calibration points as [depth_cm, litres] pairs, starting at "
                "[0, 0], depth increasing. Litres between points are "
                "interpolated. Empty uses a straight line from the tank height "
                "and capacity. When set, its last litres is the brimful "
                "capacity: keep Tank capacity equal to it."
            ),
        ),
    ]

    # boiler -------------------------------------------------------------
    e += [
        SettingDef(
            "boiler.hw_schedule",
            "json",
            "boiler",
            "Hot water schedule",
            [
                {
                    "days": ["mon", "tue", "wed", "thu", "fri", "sat", "sun"],
                    "start": "03:00",
                    "hours": 1.0,
                },
                {"days": ["fri", "sat", "sun"], "start": "16:30", "hours": 1.0},
            ],
            "Timer slots when the boiler heats hot water (days, start, hours).",
        ),
        SettingDef(
            "boiler.hw_burner_minutes_per_slot",
            "float",
            "boiler",
            "Burner minutes per hot water slot",
            33.0,
            "Minutes the burner actually fires in one hot water slot.",
            min_value=0.0,
            max_value=60.0,
            step=0.5,
        ),
        SettingDef("boiler.model", "string", "boiler", "Boiler model", ""),
        SettingDef("boiler.burner", "string", "boiler", "Burner", ""),
        SettingDef("boiler.nozzle", "float", "boiler", "Nozzle (gph)", 0.60),
        SettingDef(
            "boiler.fuel_rate_l_per_h",
            "float",
            "boiler",
            "Fuel rate (L/h)",
            2.33,
        ),
        SettingDef("boiler.input_kw", "float", "boiler", "Input (kW)", 22.1),
        SettingDef("boiler.output_kw", "float", "boiler", "Output (kW)", 21.5),
        SettingDef(
            "boiler.fuel_pump_pressure",
            "int",
            "boiler",
            "Fuel pump pressure (psi)",
            140,
        ),
        SettingDef("boiler.efficiency_pct", "float", "boiler", "Efficiency %", 99.0),
        SettingDef(
            "boiler.co2_percentage", "float", "boiler", "Flue CO2 %", 11.8
        ),
    ]

    # analysis -----------------------------------------------------------
    e += [
        SettingDef(
            "analysis.co2_per_liter",
            "float",
            "analysis",
            "CO2 per litre (kg)",
            2.54,
        ),
        SettingDef(
            "analysis.hdd_base_temperature",
            "float",
            "analysis",
            "HDD base temperature (°C)",
            15.5,
        ),
        SettingDef(
            "analysis.reference_temperature",
            "float",
            "analysis",
            "Reference temperature (°C)",
            15.0,
        ),
        SettingDef(
            "analysis.thermal_expansion_coefficient",
            "float",
            "analysis",
            "Thermal expansion coefficient",
            0.0008,
        ),
        SettingDef(
            "analysis.oil_density_at_15c",
            "float",
            "analysis",
            "Oil density at 15°C (kg/m³)",
            800.0,
        ),
        SettingDef(
            "analysis.viscosity_at_40c",
            "float",
            "analysis",
            "Viscosity at 40°C",
            1.5,
        ),
        SettingDef(
            "analysis.tank_material_conductivity",
            "float",
            "analysis",
            "Tank material conductivity",
            0.4,
        ),
        SettingDef(
            "analysis.tank_wall_thickness_m",
            "float",
            "analysis",
            "Tank wall thickness (m)",
            0.005,
        ),
        SettingDef(
            "analysis.oil_specific_heat",
            "float",
            "analysis",
            "Oil specific heat",
            2000.0,
        ),
        SettingDef(
            "analysis.ema_alpha",
            "float",
            "analysis",
            "EMA smoothing alpha",
            0.2,
            min_value=0.0,
            max_value=1.0,
        ),
        SettingDef(
            "analysis.kwh_per_liter",
            "float",
            "analysis",
            "kWh per litre",
            10.35,
        ),
    ]

    # detection ----------------------------------------------------------
    e += [
        SettingDef(
            "detection.refill_threshold_l",
            "float",
            "detection",
            "Refill threshold (L)",
            100.0,
        ),
        SettingDef(
            "detection.leak_threshold_l",
            "float",
            "detection",
            "Leak threshold (L)",
            100.0,
        ),
        SettingDef(
            "detection.max_daily_consumption_cold_l",
            "float",
            "detection",
            "Max daily consumption — cold day (L)",
            55.0,
        ),
        SettingDef(
            "detection.max_daily_consumption_warm_l",
            "float",
            "detection",
            "Max daily consumption — warm day (L)",
            30.0,
        ),
        SettingDef(
            "detection.warm_temperature_threshold_c",
            "float",
            "detection",
            "Warm temperature threshold (°C)",
            16.0,
        ),
        SettingDef(
            "detection.leak_period_days",
            "int",
            "detection",
            "Leak detection window (days)",
            3,
        ),
        SettingDef(
            "detection.leak_rate_per_day_l",
            "float",
            "detection",
            "Leak rate (L/day)",
            10.0,
        ),
        SettingDef(
            "detection.confirmed_refill_min_l",
            "float",
            "detection",
            "Confirmed refill minimum (L)",
            300.0,
            description=(
                "A level rise too fast to pass the sanity bound is trusted as a "
                "delivery when the next reading holds the new level and the "
                "rise is at least this many litres."
            ),
            min_value=0.0,
        ),
        SettingDef(
            "detection.sanity_safety_multiplier",
            "float",
            "detection",
            "Sanity-bound safety multiplier",
            2.0,
            description=(
                "Multiplier applied to the max-daily-consumption budget when "
                "deciding whether an inter-reading Δlitres is physically "
                "plausible. Lower = tighter (more spike suppression); higher "
                "= looser (only the largest spikes are caught)."
            ),
        ),
    ]

    # mqtt ---------------------------------------------------------------
    e += [
        SettingDef("mqtt.broker", "string", "mqtt", "MQTT broker host", "localhost"),
        SettingDef("mqtt.port", "int", "mqtt", "MQTT broker port", 1883),
        SettingDef("mqtt.username", "string", "mqtt", "MQTT username", ""),
        SettingDef(
            "mqtt.password",
            "secret",
            "mqtt",
            "MQTT password",
            "",
            is_secret=True,
        ),
        SettingDef(
            "mqtt.topic_readings",
            "string",
            "mqtt",
            "Readings topic (subscribe)",
            "lilygo/+/RTL_433toMQTT/Oil-SonicAdv/+",
        ),
        SettingDef(
            "mqtt.topic_readings_publish",
            "string",
            "mqtt",
            "Level topic (publish)",
            "oiltank/level",
        ),
        SettingDef(
            "mqtt.topic_analytics",
            "string",
            "mqtt",
            "Analysis topic (publish)",
            "oiltank/analysis",
        ),
        SettingDef(
            "mqtt.topic_costanalysis",
            "string",
            "mqtt",
            "Cost analysis topic (publish)",
            "oiltank/cost_analysis",
        ),
        SettingDef(
            "mqtt.topic_buying",
            "string",
            "mqtt",
            "Buying topic (publish)",
            "oiltank/buying",
            "Topic the buy planner publishes its recommendation to.",
        ),
        SettingDef(
            "mqtt.topic_nest_heating",
            "string",
            "mqtt",
            "Nest heating hours topic (subscribe)",
            "kerotrack/nest_heating",
            "Daily Nest heating hours published by Home Assistant.",
        ),
        SettingDef(
            "mqtt.timeout_minutes",
            "int",
            "mqtt",
            "Idle reconnect window (min)",
            35,
        ),
        SettingDef(
            "mqtt.broadcast_interval_minutes",
            "int",
            "mqtt",
            "Broadcast interval (min)",
            30,
        ),
    ]

    # prices -------------------------------------------------------------
    e += [
        SettingDef(
            "prices.boilerjuice_url",
            "string",
            "prices",
            "BoilerJuice URL",
            "https://www.boilerjuice.com/heating-oil-prices-england/",
        ),
        SettingDef(
            "prices.cache_ttl_seconds",
            "int",
            "prices",
            "Price cache TTL (seconds)",
            86400,
        ),
    ]

    # notifications ------------------------------------------------------
    e += [
        SettingDef(
            "notifications.apprise_urls",
            "json",
            "notifications",
            "Apprise URLs",
            [],
        ),
        SettingDef(
            "notifications.weekly_enabled",
            "bool",
            "notifications",
            "Weekly summary enabled",
            True,
        ),
        SettingDef(
            "notifications.monthly_enabled",
            "bool",
            "notifications",
            "Monthly summary enabled",
            True,
        ),
    ]

    # schedule -----------------------------------------------------------
    e += [
        # Sunday morning cadence: analysis 06:00 -> cost analysis 07:00 ->
        # notifier 08:00. Day names are used because APScheduler treats a
        # numeric 0 as Monday, not Sunday. The notifier runs daily and its
        # internal predicate picks Sunday (weekly) and the first Sunday of
        # the month (monthly).
        SettingDef(
            "schedule.analysis_cron",
            "cron",
            "schedule",
            "Analysis cron",
            "0 6 * * sun",
        ),
        SettingDef(
            "schedule.cost_analysis_cron",
            "cron",
            "schedule",
            "Cost analysis cron",
            "0 7 * * sun",
        ),
        SettingDef(
            "schedule.notifier_cron",
            "cron",
            "schedule",
            "Notifier cron",
            "0 8 * * *",
        ),
        SettingDef(
            "schedule.buying_cron",
            "cron",
            "schedule",
            "Buy planner cron",
            "0 7,13 * * *",
            "When the buy planner refreshes prices and its recommendation.",
        ),
        SettingDef(
            "schedule.buying_daily_quotes_cron",
            "cron",
            "schedule",
            "Daily supplier quotes cron",
            "30 10 * * *",
            "When suppliers that need an email address are quoted (once a day).",
        ),
        SettingDef(
            "schedule.watchdog_cron",
            "cron",
            "schedule",
            "Sensor watchdog cron",
            "*/10 * * * *",
            "How often to check that tank readings are still arriving.",
        ),
    ]

    # buying -------------------------------------------------------------
    e += [
        SettingDef(
            "buying.postcode",
            "secret",
            "buying",
            "Delivery postcode",
            "",
            "Postcode used for supplier price quotes. Stored as a secret.",
            is_secret=True,
        ),
        SettingDef(
            "buying.order_litres",
            "int",
            "buying",
            "Order size (L)",
            500,
            "Litres to quote for a typical order.",
        ),
        SettingDef(
            "buying.min_order_litres",
            "int",
            "buying",
            "Minimum order (L)",
            500,
            "Smallest order the supplier will deliver.",
        ),
        SettingDef(
            "buying.tanker",
            "string",
            "buying",
            "Tanker type",
            "standard",
            "Delivery tanker type to request in quotes.",
        ),
        SettingDef(
            "buying.providers",
            "json",
            "buying",
            "Price providers",
            ["homefuelsdirect"],
            "Supplier price providers to query, by identifier.",
        ),
        SettingDef(
            "buying.quote_email_pattern",
            "secret",
            "buying",
            "Quote email pattern",
            "",
            "Address given to suppliers that need one, e.g. {site}@your-domain. "
            "{site} becomes the supplier name. Empty skips those suppliers.",
            is_secret=True,
        ),
        SettingDef(
            "buying.trigger_ppl",
            "float",
            "buying",
            "Buy trigger (pence per litre)",
            0.0,
            "Recommend buying when the real price per litre (VAT, delivery and "
            "fees included) drops to this level. 0 disables.",
        ),
        SettingDef(
            "buying.safe_fill_pct",
            "float",
            "buying",
            "Safe fill fraction",
            0.95,
            "Maximum fraction of tank capacity an order may fill.",
        ),
        SettingDef(
            "buying.warn_days",
            "int",
            "buying",
            "Warning horizon (days)",
            14,
            "Warn when projected days to reserve fall below this.",
        ),
        SettingDef(
            "buying.lead_time_days",
            "int",
            "buying",
            "Delivery lead time (days)",
            14,
            "Typical days from order to delivery.",
        ),
        SettingDef(
            "buying.winter_lead_extra_days",
            "int",
            "buying",
            "Winter extra lead time (days)",
            7,
            "Extra lead time added over winter.",
        ),
    ]

    # projection ---------------------------------------------------------
    e += [
        SettingDef(
            "projection.hybrid",
            "json",
            "projection",
            "Forecast comparison",
            {},
            "Opt in with installed (YYYY-MM-DD), latitude and longitude. "
            "Coordinates are sent to Open-Meteo for the comparison only.",
        ),
        SettingDef(
            "projection.reserve_l",
            "float",
            "projection",
            "Reserve level (L)",
            100.0,
            "Level treated as empty when projecting run-out.",
        ),
        SettingDef(
            "projection.active_scenario",
            "string",
            "projection",
            "Active scenario",
            "normal",
            "Name of the scenario in the scenarios setting to project with.",
        ),
        SettingDef(
            "projection.scenarios",
            "json",
            "projection",
            "Scenarios",
            {
                "normal": {},
                "mild_then_cold": {"11": 0.8, "12": 0.8, "1": 0.8, "2": 1.5},
                "cold": {"11": 1.3, "12": 1.3, "1": 1.3, "2": 1.3, "3": 1.3},
            },
            "Per scenario, a month number to consumption multiplier map.",
        ),
    ]

    # alerts -------------------------------------------------------------
    e += [
        SettingDef(
            "alerts.low_level_threshold_pct",
            "float",
            "alerts",
            "Low-level alert threshold (%)",
            20.0,
            min_value=0.0,
            max_value=100.0,
        ),
        SettingDef(
            "alerts.sensor_silence_minutes",
            "int",
            "alerts",
            "No readings alert after (minutes)",
            90,
            description=(
                "Send a notification when no tank reading has arrived for this "
                "long, and another when readings resume. 0 turns it off."
            ),
            min_value=0,
        ),
    ]

    # currency -----------------------------------------------------------
    e += [
        SettingDef("currency.symbol", "string", "currency", "Currency symbol", "£"),
    ]

    # web ----------------------------------------------------------------
    e += [
        SettingDef(
            "web.theme_default",
            "string",
            "web",
            "Default theme",
            "system",
        ),
        SettingDef("web.title", "string", "web", "Page title", "KeroTrack"),
    ]

    return e


SETTINGS_CATALOGUE: dict[str, SettingDef] = {entry.key: entry for entry in _entries()}


def get_setting_def(key: str) -> SettingDef:
    """Return the catalogue entry for `key`, raising `KeyError` if unknown."""
    if key not in SETTINGS_CATALOGUE:
        raise KeyError(f"unknown_setting: {key}")
    return SETTINGS_CATALOGUE[key]


def all_keys() -> list[str]:
    return list(SETTINGS_CATALOGUE.keys())


def keys_in_group(group: GroupName) -> list[str]:
    return [k for k, v in SETTINGS_CATALOGUE.items() if v.group == group]
