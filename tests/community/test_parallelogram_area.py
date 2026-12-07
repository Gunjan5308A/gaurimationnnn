import math

import pytest

from manimate.components.community.parallelogram_area import (
    _parallelogram_vertices,
    _polygon_area,
    _range,
    _title_ok,
)


@pytest.mark.parametrize("shift", [-1.2, -0.4, 0, 0.4, 1.2])
def test_shear_does_not_change_area(shift):
    vertices = _parallelogram_vertices(3.4, 2.1, shift)

    assert _polygon_area(vertices) == pytest.approx(3.4 * 2.1)


def test_different_shears_produce_different_shapes_with_equal_area():
    left = _parallelogram_vertices(3.4, 2.1, -0.9)
    right = _parallelogram_vertices(3.4, 2.1, 0.9)

    assert left != right
    assert _polygon_area(left) == pytest.approx(_polygon_area(right))


@pytest.mark.parametrize("value", [2.8, 3.4, 4.2])
def test_range_accepts_boundaries_and_in_range_values(value):
    assert _range(2.8, 4.2)(value) is None


@pytest.mark.parametrize("value", [2.7, 4.3, math.nan, math.inf, -math.inf])
def test_range_rejects_out_of_range_and_non_finite_values(value):
    assert _range(2.8, 4.2)(value) is not None


def test_title_validation():
    assert _title_ok("Area proof") is None
    assert _title_ok("") is not None
    assert _title_ok("x" * 61) is not None
