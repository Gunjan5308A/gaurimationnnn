import math

import pytest

from manimate.components.community.triangle_equal_area import (
    _polygon_area, _range, _title_ok, _triangle_vertices,
)


@pytest.mark.parametrize("left,right", [(0.3, 1.2), (1.0, 0.6), (1.2, 0.3)])
def test_different_tips_give_equal_areas_on_the_same_base_and_height(left, right):
    first = _polygon_area(_triangle_vertices(3.6, 2.2, -left))
    second = _polygon_area(_triangle_vertices(3.6, 2.2, right))

    assert first == pytest.approx(second) == pytest.approx(0.5 * 3.6 * 2.2)


def test_the_two_triangles_are_actually_different_shapes():
    first = _triangle_vertices(3.6, 2.2, -1.0)
    second = _triangle_vertices(3.6, 2.2, 0.6)

    assert first != second


@pytest.mark.parametrize("value", [0.3, 0.9, 1.2])
def test_range_accepts_boundaries_and_in_range_values(value):
    assert _range(0.3, 1.2)(value) is None


@pytest.mark.parametrize("value", [0.2, 1.3, math.nan, math.inf, -math.inf])
def test_range_rejects_out_of_range_and_non_finite_values(value):
    assert _range(0.3, 1.2)(value) is not None


def test_title_validation():
    assert _title_ok("Different tips, equal areas") is None
    assert _title_ok("") is not None
    assert _title_ok("x" * 61) is not None
