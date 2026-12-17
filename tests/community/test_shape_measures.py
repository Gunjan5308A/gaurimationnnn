import math

import pytest

from manimate.components.community.shape_measures import _measures, _range, _title_ok


@pytest.mark.parametrize("length,width", [(3.2, 2.2), (7.0, 3.0), (1.0, 4.5)])
def test_a_rectangle_multiplies_its_edges_and_adds_them_twice(length, width):
    area, perimeter, height = _measures("rectangle", length, width)

    assert area == pytest.approx(length * width)
    assert perimeter == pytest.approx(2 * (length + width))
    assert height == pytest.approx(width)


@pytest.mark.parametrize("side", [1.0, 3.2, 4.5])
def test_a_square_uses_one_side_for_both_formulas(side):
    area, perimeter, height = _measures("square", side, 99.0)

    assert height == pytest.approx(side)
    assert area == pytest.approx(side * side)
    assert perimeter == pytest.approx(4 * side)


def test_a_square_ignores_the_width_it_was_given():
    assert _measures("square", 3.0, 1.5) == _measures("square", 3.0, 2.5)


@pytest.mark.parametrize("value", [1.0, 4.0, 7.0])
def test_range_accepts_boundaries_and_in_range_values(value):
    assert _range(1.0, 7.0)(value) is None


@pytest.mark.parametrize("value", [0.9, 7.1, math.nan, math.inf, -math.inf])
def test_range_rejects_out_of_range_and_non_finite_values(value):
    assert _range(1.0, 7.0)(value) is not None


def test_title_validation():
    assert _title_ok("Area and perimeter") is None
    assert _title_ok("") is not None
    assert _title_ok("x" * 61) is not None
