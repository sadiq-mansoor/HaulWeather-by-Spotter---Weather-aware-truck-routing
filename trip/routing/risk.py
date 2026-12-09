"""Sustained mph, rain/snow inches in the preceding hour, cargo pounds."""

import math
from enum import IntEnum


class Risk(IntEnum):
    LOW = 0
    MODERATE = 1
    HIGH = 2
    SEVERE = 3
    NO_TRAVEL = 4


# Ordered upper bounds for Low through No Travel. True includes the endpoint.
BANDS = {
    "wind": ((25, False), (35, False), (45, False), (55, False), (math.inf, True)),
    "rain": ((0.10, False), (0.25, False), (0.50, False), (1.00, True), (math.inf, True)),
    "snow": ((0.5, False), (1.0, False), (2.0, False), (3.0, True), (math.inf, True)),
}
LOAD_RULES = {Risk.HIGH: (40000, Risk.SEVERE), Risk.SEVERE: (30000, Risk.NO_TRAVEL)}


def band(field, value):
    for severity, (upper, inclusive) in zip(Risk, BANDS[field]):
        if value < upper or (inclusive and value == upper):
            return severity


def classify(wind, rain, snow):
    if any(v is None or not math.isfinite(v) or v < 0 for v in (wind, rain, snow)):
        return None
    return max(band("wind", wind), band("rain", rain), band("snow", snow))


def apply_load(base, wind, load):
    if base is None:
        return None
    rule = LOAD_RULES.get(band("wind", wind))
    return max(base, rule[1]) if rule and load > rule[0] else base


def level(wind, rain, snow, load, gust=None):
    return apply_load(classify(wind, rain, snow), wind, load)


def reason(wind, rain, snow, load):
    base = classify(wind, rain, snow)
    if base is None:
        return "Missing forecast"
    if apply_load(base, wind, load) > base:
        threshold, _ = LOAD_RULES[band("wind", wind)]
        return f"wind {wind:g} mph + cargo {load:,.0f} lb > {threshold:,} lb"
    if base == Risk.LOW:
        return "no active condition"
    return ", ".join(
        f"{field} {reading} {unit}"
        for field, value, reading, unit in (
            ("wind", wind, f"{wind:g}", "mph"),
            ("rain", rain, f"{rain:.2f}", "in/hr"),
            ("snow", snow, f"{snow:.2f}", "in/hr"),
        )
        if band(field, value) == base
    )
