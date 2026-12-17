import math

import pytest

from manimate.components.community.parallelogram_pair import (
    _parallelogram_vertices, _polygon_area, _range, _title_ok,
)


@pytest.mark.parametrize("left,right", [(0.3, 1.2), (0.9, 0.9), (1.2, 0.3)])
def test_equal_base_and_height_give_equal_areas_whatever_the_slant(left, right):
    first = _polygon_area(_parallelogram_vertices(3.0, 2.1, -left))
    second = _polygon_area(_parallelogram_vertices(3.0, 2.1, right))

    assert first == pytest.approx(second) == pytest.approx(3.0 * 2.1)


def test_the_two_parallelograms_are_actually_different_shapes():
    first = _parallelogram_vertices(3.0, 2.1, -0.9)
    second = _parallelogram_vertices(3.0, 2.1, 0.9)

    assert first != second
    assert _polygon_area(first) == pytest.approx(_polygon_area(second))


@pytest.mark.parametrize("value", [2.4, 3.0, 4.0])
def test_range_accepts_boundaries_and_in_range_values(value):
    assert _range(2.4, 4.0)(value) is None


@pytest.mark.parametrize("value", [2.3, 4.1, math.nan, math.inf, -math.inf])
def test_range_rejects_out_of_range_and_non_finite_values(value):
    assert _range(2.4, 4.0)(value) is not None


def test_title_validation():
    assert _title_ok("Same base, same height, same area") is None
    assert _title_ok("") is not None
    assert _title_ok("x" * 61) is not None
