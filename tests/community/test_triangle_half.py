import math

import pytest

from manimate.components.community.triangle_half import (
    _parallelogram_vertices, _polygon_area, _range, _title_ok,
)


@pytest.mark.parametrize("shear", [-1.2, -0.4, 0.4, 1.2])
def test_the_cut_triangle_is_exactly_half_the_parallelogram(shear):
    whole = _parallelogram_vertices(3.6, 2.2, shear)
    on_the_base = (whole[0], whole[1], whole[2])

    assert _polygon_area(on_the_base) == pytest.approx(0.5 * 3.6 * 2.2)
    assert _polygon_area(on_the_base) == pytest.approx(_polygon_area(whole) / 2)


def test_the_two_halves_are_congruent():
    whole = _parallelogram_vertices(3.6, 2.2, 1.0)
    first = (whole[0], whole[1], whole[2])
    second = (whole[0], whole[2], whole[3])

    assert _polygon_area(first) == pytest.approx(_polygon_area(second))


@pytest.mark.parametrize("value", [2.8, 3.6, 4.2])
def test_range_accepts_boundaries_and_in_range_values(value):
    assert _range(2.8, 4.2)(value) is None


@pytest.mark.parametrize("value", [2.7, 4.3, math.nan, math.inf, -math.inf])
def test_range_rejects_out_of_range_and_non_finite_values(value):
    assert _range(2.8, 4.2)(value) is not None


def test_title_validation():
    assert _title_ok("Cut once, get two halves") is None
    assert _title_ok("") is not None
    assert _title_ok("x" * 61) is not None
