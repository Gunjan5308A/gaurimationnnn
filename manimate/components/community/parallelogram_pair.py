"""Two parallelograms with the same base and the same height but different slants, shown to have equal areas."""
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


def _parallelogram_vertices(base: float, height: float, top_shift: float) -> tuple[tuple[float, float], ...]:
    return ((0.0, 0.0), (base, 0.0), (base + top_shift, height), (top_shift, height))


def _polygon_area(vertices: tuple[tuple[float, float], ...]) -> float:
    terms = [
        x1 * y2 - x2 * y1
        for (x1, y1), (x2, y2) in zip(vertices, (*vertices[1:], vertices[0]))
    ]
    return abs(math.fsum(terms)) / 2


@component(
    "parallelogram_pair",
    "Two parallelograms on one base between the same parallels: different slants, but both b × h.",
    {
        "base_length": P("number", "Length of each shared base, from 2.4 to 4", default=3.0,
                         validator=_range(2.4, 4.0)),
        "height": P("number", "Distance between the parallel lines, from 1.5 to 2.8", default=2.1,
                    validator=_range(1.5, 2.8)),
        "shear_left": P("number", "How far the left one's top leans left, from 0.3 to 1.2", default=0.9,
                        validator=_range(0.3, 1.2)),
        "shear_right": P("number", "How far the right one's top leans right, from 0.3 to 1.2", default=0.9,
                         validator=_range(0.3, 1.2)),
        "title": P("string", "Short heading for the picture", default="Same base, same height, same area",
                   validator=_title_ok),
    },
    {"base_length": 3.0, "height": 2.1, "shear_left": 0.9, "shear_right": 0.9,
     "title": "Same base, same height, same area"},
    domain="geometry",
)
def parallelogram_pair(
    ctx: Ctx,
    base_length: float = 3.0,
    height: float = 2.1,
    shear_left: float = 0.9,
    shear_right: float = 0.9,
    title: str = "Same base, same height, same area",
) -> None:
    bottom_y = -1.0
    top_y = bottom_y + height
    centres = (-2.6, 2.6)

    def at(cx: float, x: float, y: float) -> tuple[float, float, float]:
        return (cx + x - base_length / 2, y + bottom_y, 0)

    def shape(cx: float, top_shift: float, color: str) -> Polygon:
        points = [at(cx, x, y) for x, y in _parallelogram_vertices(base_length, height, top_shift)]
        return Polygon(*points, color=color, fill_color=color, fill_opacity=0.3, stroke_width=4)

    left = shape(centres[0], -shear_left, theme.ACCENT)   # leans left
    right = shape(centres[1], shear_right, theme.PURPLE)  # leans right

    head = ctx.heading(title)
    lower_parallel = DashedLine((-5.6, bottom_y, 0), (5.6, bottom_y, 0), color=theme.MUTED, dash_length=0.16)
    upper_parallel = DashedLine((-5.6, top_y, 0), (5.6, top_y, 0), color=theme.MUTED, dash_length=0.16)
    bases = VGroup(
        Line(at(centres[0], 0, 0), at(centres[0], base_length, 0), color=theme.GOOD, stroke_width=7),
        Line(at(centres[1], 0, 0), at(centres[1], base_length, 0), color=theme.GOOD, stroke_width=7),
    )
    altitudes = VGroup(
        DashedLine(at(centres[0], base_length / 2, height), at(centres[0], base_length / 2, 0),
                   color=theme.YELLOW, dash_length=0.12, stroke_width=3),
        DashedLine(at(centres[1], base_length / 2, height), at(centres[1], base_length / 2, 0),
                   color=theme.YELLOW, dash_length=0.12, stroke_width=3),
    )
    base_texts = VGroup(
        label(f"b = {base_length:g}", 21, theme.GOOD).move_to(at(centres[0], base_length / 2, -0.4)),
        label(f"b = {base_length:g}", 21, theme.GOOD).move_to(at(centres[1], base_length / 2, -0.4)),
    )
    height_text = label(f"h = {height:g}", 21, theme.YELLOW).next_to(
        at(centres[0], base_length / 2, height / 2), RIGHT, buff=0.14)
    parallel_text = label("the same parallel lines", 18, theme.MUTED).move_to((0, top_y + 0.32, 0))
    area = _polygon_area(_parallelogram_vertices(base_length, height, shear_left))
    area_text = label(f"A₁ = A₂ = b × h = {area:.2f}", 27, theme.FG).move_to((0, bottom_y - 1.0, 0))

    visual = VGroup(head, lower_parallel, upper_parallel, left, right, bases, altitudes,
                    base_texts, height_text, parallel_text, area_text)
    ctx.fit(visual)

    ctx.play(FadeIn(head), FadeIn(lower_parallel), FadeIn(upper_parallel), run_time=min(0.8, ctx.remaining))
    ctx.play(Create(left), FadeIn(base_texts[0]), run_time=min(0.8, ctx.remaining))
    ctx.play(Create(right), FadeIn(base_texts[1]), run_time=min(0.8, ctx.remaining))
    ctx.play(Create(altitudes), FadeIn(height_text), FadeIn(parallel_text), run_time=min(0.7, ctx.remaining))
    ctx.play(Indicate(left, color=theme.ACCENT), Indicate(right, color=theme.PURPLE),
             run_time=min(0.8, ctx.remaining))
    ctx.play(FadeIn(area_text), run_time=min(0.6, ctx.remaining))
    ctx.finish()
