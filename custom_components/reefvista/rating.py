"""Rating of a value against its target range, the same rule as the ReefVista apps (`nearRange` in app.js)."""

from __future__ import annotations

# A value at most 25 % of the width of the target range outside it (with only one bound: 25 % of that bound) is "just
# outside" – shown in gold in ReefVista instead of bordeaux.
NEAR_SHARE = 0.25

IN_RANGE = "in_range"
NEAR_LOW = "near_low"
NEAR_HIGH = "near_high"
LOW = "low"
HIGH = "high"
NO_RANGE = "no_range"

RATINGS = [IN_RANGE, NEAR_LOW, NEAR_HIGH, LOW, HIGH, NO_RANGE]


def rate(value: float | None, low: float | None, high: float | None) -> str | None:
    """Return the rating of `value` against the range `low`–`high` (either may be missing), None without a value."""
    if value is None:
        return None
    if low is None and high is None:
        return NO_RANGE
    width = high - low if low is not None and high is not None else abs(low if low is not None else high)
    tolerance = width * NEAR_SHARE
    if low is not None and value < low:
        return NEAR_LOW if tolerance > 0 and low - value <= tolerance else LOW
    if high is not None and value > high:
        return NEAR_HIGH if tolerance > 0 and value - high <= tolerance else HIGH
    return IN_RANGE
