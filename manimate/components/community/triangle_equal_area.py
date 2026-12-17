"""Two triangles on one base between the same parallel lines, drawn with different tips but the same area."""
from __future__ import annotations

import math

from manim import RIGHT, Create, DashedLine, FadeIn, Indicate, Line, Polygon, VGroup

from ... import theme
from ...ctx import Ctx, label
from ...registry import Param as P, component


def _range(low: float, high: float):
    return lambda value: None if math.isfinite(value) and low <= value <= high else f"must be between {low:g} and {high:g}"


def _title_ok(value: str) -> str | None:
    return None if value.strip() and len(value) <= 60 else "must contain 1 to 60 characters"


def _triangle_vertices(base: float, height: float, apex_shift: float) -> tuple[tuple[float, float], ...]:
    return ((-base / 2, 0.0), (base / 2, 0.0), (apex_shift, height))


def _polygon_area(vertices: tuple[tuple[float, float], ...]) -> float:
    terms = [
        x1 * y2 - x2 * y1
        for (x1, y1), (x2, y2) in zip(vertices, (*vertices[1:], vertices[0]))
    ]
    return abs(math.fsum(terms)) / 2


@component(
    "triangle_equal_area",
    "Two differently shaped triangles sharing one base between the same parallel lines, with equal areas.",
    {
        "base_length": P("number", "Length of the shared horizontal base, from 2.8 to 6", default=3.6,
                         validator=_range(2.8, 6.0)),
        "height": P("number", "Distance between the parallel lines, from 1.5 to 4", default=2.2,
                    validator=_range(1.5, 4.0)),
        "shear_left": P("number", "How far the left triangle's tip leans left, from 0.3 to 1.2", default=1.0,
                        validator=_range(0.3, 1.2)),
        "shear_right": P("number", "How far the right triangle's tip leans right, from 0.3 to 1.2", default=0.6,
                         validator=_range(0.3, 1.2)),
        "title": P("string", "Short heading for the picture", default="Different tips, equal areas",
                   validator=_title_ok),
    },
    {"base_length": 3.6, "height": 2.2, "shear_left": 1.0, "shear_right": 0.6,
     "title": "Different tips, equal areas"},
    domain="geometry",
)
def triangle_equal_area(
    ctx: Ctx,
    base_length: float = 3.6,
    height: float = 2.2,
    shear_left: float = 1.0,
    shear_right: float = 0.6,
    title: str = "Different tips, equal areas",
) -> None:
    bottom_y = -0.7 - 0.75 * max(0.0, height - 2.8)  # extra-tall triangles drop so they clear the heading
    top_y = bottom_y + height
    left_x, right_x = -base_length / 2, base_length / 2

    def triangle(apex_shift: float, color: str) -> Polygon:
        points = [(x, y + bottom_y, 0) for x, y in _triangle_vertices(base_length, height, apex_shift)]
        return Polygon(*points, color=color, fill_color=color, fill_opacity=0.3, stroke_width=4)

    first = triangle(-shear_left, theme.ACCENT)
    second = triangle(shear_right, theme.PURPLE)
    head = ctx.heading(title)
    lower_parallel = DashedLine((-5.2, bottom_y, 0), (5.2, bottom_y, 0), color=theme.MUTED, dash_length=0.16)
    upper_parallel = DashedLine((-5.2, top_y, 0), (5.2, top_y, 0), color=theme.MUTED, dash_length=0.16)
    base = Line((left_x, bottom_y, 0), (right_x, bottom_y, 0), color=theme.GOOD, stroke_width=7)
    altitude = DashedLine((shear_right, top_y, 0), (shear_right, bottom_y, 0), color=theme.YELLOW,
                          dash_length=0.12, stroke_width=3)
    base_text = label(f"shared base b = {base_length:g}", 21, theme.GOOD).move_to((0, bottom_y - 0.38, 0))
    height_text = label("same h", 20, theme.YELLOW).next_to((shear_right, (bottom_y + top_y) / 2, 0), RIGHT,
                                                            buff=0.12)
    parallel_text = label("same parallel lines", 18, theme.MUTED).move_to((-3.4, (bottom_y + top_y) / 2, 0))
    area = _polygon_area(_triangle_vertices(base_length, height, shear_right))
    area_text = label(f"A₁ = A₂ = ½ b h = {area:.2f}", 27, theme.FG).move_to((0, bottom_y - 1.0, 0))

    visual = VGroup(head, lower_parallel, upper_parallel, first, second, base, altitude,
                    base_text, height_text, parallel_text, area_text)
    ctx.fit(visual)

    ctx.play(FadeIn(head), FadeIn(lower_parallel), FadeIn(upper_parallel), run_time=min(0.8, ctx.remaining))
    ctx.play(Create(base), FadeIn(base_text), run_time=min(0.7, ctx.remaining))
    ctx.play(Create(first), run_time=min(0.7, ctx.remaining))
    ctx.play(Create(second), run_time=min(0.7, ctx.remaining))
    ctx.play(Create(altitude), FadeIn(height_text), FadeIn(parallel_text), run_time=min(0.7, ctx.remaining))
    ctx.play(Indicate(first, color=theme.ACCENT), Indicate(second, color=theme.PURPLE),
             run_time=min(0.8, ctx.remaining))
    ctx.play(FadeIn(area_text), run_time=min(0.6, ctx.remaining))
    ctx.finish()
