import math

import pytest

from manimate.components.community.triangle_area import _polygon_area, _range, _title_ok, _triangle_vertices


@pytest.mark.parametrize("base,height", [(2.8, 1.5), (3.6, 2.2), (4.2, 2.8)])
@pytest.mark.parametrize("shift", [-1.2, 0.0, 1.2])
def test_area_is_half_base_times_height(base, height, shift):
    area = _polygon_area(_triangle_vertices(base, height, shift))

    assert area == pytest.approx(0.5 * base * height)


def test_moving_the_apex_changes_the_shape_but_not_the_area():
    upright = _triangle_vertices(3.6, 2.2, 0.0)
    leaning = _triangle_vertices(3.6, 2.2, 1.2)

    assert upright != leaning
    assert _polygon_area(upright) == pytest.approx(_polygon_area(leaning))


@pytest.mark.parametrize("value", [2.8, 3.6, 6.0])
def test_range_accepts_boundaries_and_in_range_values(value):
    assert _range(2.8, 6.0)(value) is None


@pytest.mark.parametrize("value", [2.7, 6.1, math.nan, math.inf, -math.inf])
def test_range_rejects_out_of_range_and_non_finite_values(value):
    assert _range(2.8, 6.0)(value) is not None


def test_title_validation():
    assert _title_ok("Base, height, area") is None
    assert _title_ok("") is not None
    assert _title_ok("x" * 61) is not None
