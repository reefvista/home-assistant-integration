"""The rating follows the rule of the ReefVista apps: up to 25 % of the range width outside is "near"."""

import pytest

from custom_components.reefvista.rating import HIGH, IN_RANGE, LOW, NEAR_HIGH, NEAR_LOW, NO_RANGE, rate


@pytest.mark.parametrize(
    ("value", "low", "high", "expected"),
    [
        (425, 400, 450, IN_RANGE),
        (400, 400, 450, IN_RANGE),
        (390, 400, 450, NEAR_LOW),  # 10 below, tolerance 12,5
        (387.5, 400, 450, NEAR_LOW),
        (387, 400, 450, LOW),
        (462, 400, 450, NEAR_HIGH),
        (463, 400, 450, HIGH),
        (0.06, None, 0.05, NEAR_HIGH),  # only an upper bound: 25 % of it
        (0.07, None, 0.05, HIGH),
        (5, 6, None, NEAR_LOW),
        (1, None, None, NO_RANGE),
        (None, 400, 450, None),
    ],
)
def test_rate(value, low, high, expected):
    assert rate(value, low, high) == expected


def test_zero_bound_has_no_near_zone():
    assert rate(0.01, None, 0) == HIGH
