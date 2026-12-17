import math

import pytest

from manimate.components.community.circle_area import _measures, _range, _title_ok


@pytest.mark.parametrize("radius", [1.0, 1.6, 2.4])
def test_area_and_circumference_are_the_circle_formulas(radius):
    area, circumference = _measures(radius)

    assert area == pytest.approx(math.pi * radius ** 2)
    assert circumference == pytest.approx(2 * math.pi * radius)


def test_doubling_the_radius_quadruples_the_area_and_doubles_the_boundary():
    small_area, small_circle = _measures(1.0)
    large_area, large_circle = _measures(2.0)

    assert large_area == pytest.approx(4 * small_area)
    assert large_circle == pytest.approx(2 * small_circle)


@pytest.mark.parametrize("value", [1.0, 1.6, 2.4])
def test_range_accepts_boundaries_and_in_range_values(value):
    assert _range(1.0, 2.4)(value) is None


@pytest.mark.parametrize("value", [0.9, 2.5, math.nan, math.inf, -math.inf])
def test_range_rejects_out_of_range_and_non_finite_values(value):
    assert _range(1.0, 2.4)(value) is not None


def test_title_validation():
    assert _title_ok("Area and perimeter of a circle") is None
    assert _title_ok("") is not None
    assert _title_ok("x" * 61) is not None
