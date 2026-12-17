import math

import pytest

from manimate.components.community.square_of_sum import _range, _regions, _title_ok


@pytest.mark.parametrize("a,b", [(1.4, 1.0), (2.0, 1.2), (2.6, 3.0)])
def test_the_four_pieces_add_up_to_the_square_of_the_sum(a, b):
    big, small, rectangle = _regions(a, b)

    assert big == pytest.approx(a * a)
    assert small == pytest.approx(b * b)
    assert rectangle == pytest.approx(a * b)
    assert big + small + 2 * rectangle == pytest.approx((a + b) ** 2)


def test_the_two_middle_rectangles_are_identical():
    _, _, rectangle = _regions(2.0, 1.2)

    assert rectangle == pytest.approx(2.0 * 1.2)


@pytest.mark.parametrize("value", [1.4, 2.0, 2.6])
def test_a_range_accepts_boundaries_and_in_range_values(value):
    assert _range(1.4, 2.6)(value) is None


@pytest.mark.parametrize("value", [1.3, 2.7, math.nan, math.inf, -math.inf])
def test_a_range_rejects_out_of_range_and_non_finite_values(value):
    assert _range(1.4, 2.6)(value) is not None


def test_title_validation():
    assert _title_ok("(a + b)² in four pieces") is None
    assert _title_ok("") is not None
    assert _title_ok("x" * 61) is not None
