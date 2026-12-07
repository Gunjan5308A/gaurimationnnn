"""Visual proof that parallelograms on the same base and between the same parallels have equal area."""
from __future__ import annotations

import math

from manim import (
    DOWN, RIGHT, Create, DashedLine, FadeIn, Indicate, Line, Polygon, Transform, VGroup,
)

from ... import theme
from ...ctx import Ctx, label
from ...registry import Param as P, component


def _range(low: float, high: float):
    return lambda value: None if math.isfinite(value) and low <= value <= high else f"must be between {low:g} and {high:g}"


def _title_ok(value: str) -> str | None:
    return None if value.strip() and len(value) <= 60 else "must contain 1 to 60 characters"


def _parallelogram_vertices(base: float, height: float, top_shift: float) -> tuple[tuple[float, float], ...]:
    return ((0.0, 0.0), (base, 0.0), (base + top_shift, height), (top_shift, height))


def _polygon_area(vertices: tuple[tuple[float, float], ...]) -> float:
    terms = [
        x1 * y2 - x2 * y1
        for (x1, y1), (x2, y2) in zip(vertices, (*vertices[1:], vertices[0]))
    ]
    return abs(math.fsum(terms)) / 2


@component(
    "parallelogram_area",
    "Shears a parallelogram while keeping its base and parallel boundaries fixed, showing the unchanged height and area b × h.",
    {
        "base_length": P("number", "Length of the shared horizontal base, from 2.8 to 4.2", default=3.4,
                         validator=_range(2.8, 4.2)),
        "height": P("number", "Perpendicular distance between the parallel lines, from 1.5 to 2.8", default=2.1,
                    validator=_range(1.5, 2.8)),
        "shear": P("number", "How far the top edge shifts horizontally in either direction, from 0.3 to 1.2", default=0.9,
                   validator=_range(0.3, 1.2)),
        "title": P("string", "Short heading for the visual proof", default="Same base, same height", validator=_title_ok),
    },
    {"base_length": 3.4, "height": 2.1, "shear": 0.9, "title": "Same base, same height"},
    domain="geometry",
)
def parallelogram_area(
    ctx: Ctx,
    base_length: float = 3.4,
    height: float = 2.1,
    shear: float = 0.9,
    title: str = "Same base, same height",
) -> None:
    bottom_y = -0.7
    top_y = bottom_y + height
    left_x, right_x = -base_length / 2, base_length / 2
    start = (left_x, bottom_y, 0)
    end = (right_x, bottom_y, 0)

    def shape(top_shift: float, color: str) -> Polygon:
        vertices = _parallelogram_vertices(base_length, height, top_shift)
        points = [(x + left_x, y + bottom_y, 0) for x, y in vertices]
        return Polygon(*points, color=color, fill_color=color, fill_opacity=0.32, stroke_width=4)

    current = shape(-shear, theme.ACCENT)
    target = shape(shear, theme.PURPLE)
    title_text = ctx.heading(title)
    lower_parallel = DashedLine((-5.2, bottom_y, 0), (5.2, bottom_y, 0), color=theme.MUTED, dash_length=0.16)
    upper_parallel = DashedLine((-5.2, top_y, 0), (5.2, top_y, 0), color=theme.MUTED, dash_length=0.16)
    base = Line(start, end, color=theme.GOOD, stroke_width=7)
    altitude = DashedLine((0, bottom_y, 0), (0, top_y, 0), color=theme.YELLOW, dash_length=0.12, stroke_width=3)
    base_text = label(f"shared base b = {base_length:g}", 20, theme.GOOD).move_to((0, bottom_y - 0.35, 0))
    height_text = label("h", 22, theme.YELLOW).next_to((0, (bottom_y + top_y) / 2, 0), RIGHT, buff=0.12)
    parallel_text = label("same parallel lines", 18, theme.MUTED).move_to((4.1, (bottom_y + top_y) / 2, 0))
    area = _polygon_area(_parallelogram_vertices(base_length, height, shear))
    area_text = label(f"Area = b × h = {area:.2f}", 27, theme.FG).move_to((0, -1.72, 0))

    visual = VGroup(
        title_text, lower_parallel, upper_parallel, current, base, altitude,
        base_text, height_text, parallel_text, area_text,
    )
    original_center, original_width = visual.get_center(), visual.width
    ctx.fit(visual)
    fit_scale = visual.width / original_width
    target.scale(fit_scale, about_point=original_center)
    target.shift(visual.get_center() - original_center)

    ctx.play(FadeIn(visual), run_time=0.8)
    ctx.play(Transform(current, target), run_time=min(1.4, ctx.remaining))
    ctx.play(Indicate(base, color=theme.GOOD), Indicate(altitude, color=theme.YELLOW),
             run_time=min(0.8, ctx.remaining))
    ctx.play(Indicate(area_text, color=theme.GOOD), run_time=min(0.7, ctx.remaining))
    ctx.finish()
