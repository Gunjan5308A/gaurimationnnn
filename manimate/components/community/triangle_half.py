"""A parallelogram cut along its diagonal into two equal triangles, showing why the triangle is half."""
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
    "triangle_half",
    "A parallelogram split by one diagonal into two congruent triangles, so each holds half the area b × h.",
    {
        "base_length": P("number", "Length of the horizontal base, from 2.8 to 4.2", default=3.6,
                         validator=_range(2.8, 4.2)),
        "height": P("number", "Perpendicular distance between the parallel lines, from 1.5 to 2.8", default=2.2,
                    validator=_range(1.5, 2.8)),
        "shear": P("number", "How far the top edge shifts sideways, from 0.3 to 1.2", default=1.0,
                   validator=_range(0.3, 1.2)),
        "title": P("string", "Short heading for the picture", default="Cut once, get two halves",
                   validator=_title_ok),
    },
    {"base_length": 3.6, "height": 2.2, "shear": 1.0, "title": "Cut once, get two halves"},
    domain="geometry",
)
def triangle_half(
    ctx: Ctx,
    base_length: float = 3.6,
    height: float = 2.2,
    shear: float = 1.0,
    title: str = "Cut once, get two halves",
) -> None:
    bottom_y = -0.7
    left_x = -base_length / 2

    def at(x: float, y: float) -> tuple[float, float, float]:
        return (x + left_x, y + bottom_y, 0)

    whole_vertices = _parallelogram_vertices(base_length, height, shear)
    whole = Polygon(*[at(x, y) for x, y in whole_vertices], color=theme.MUTED,
                    fill_color=theme.MUTED, fill_opacity=0.12, stroke_width=4)
    cut_vertices = (whole_vertices[0], whole_vertices[1], whole_vertices[2])  # the triangle on the base
    half = Polygon(*[at(x, y) for x, y in cut_vertices], color=theme.ACCENT,
                   fill_color=theme.ACCENT, fill_opacity=0.34, stroke_width=4)
    diagonal = Line(at(*whole_vertices[0]), at(*whole_vertices[2]), color=theme.PURPLE, stroke_width=6)
    base = Line(at(*whole_vertices[0]), at(*whole_vertices[1]), color=theme.GOOD, stroke_width=7)
    altitude = DashedLine(at(base_length / 2, height), at(base_length / 2, 0), color=theme.YELLOW,
                          dash_length=0.12, stroke_width=3)

    head = ctx.heading(title)
    base_text = label(f"base b = {base_length:g}", 21, theme.GOOD).move_to(at(base_length / 2, -0.38))
    height_text = label("h", 24, theme.YELLOW).next_to(at(base_length / 2, height / 2), RIGHT, buff=0.12)
    whole_area = _polygon_area(whole_vertices)
    half_text = label(f"½ b h = {whole_area / 2:.2f}", 28, theme.ACCENT).move_to(
        at(base_length * 0.75, height * 0.35))
    area_text = label(f"parallelogram = b × h = {whole_area:.2f}", 24, theme.FG).move_to(
        at(base_length / 2, -1.02))

    visual = VGroup(head, whole, half, diagonal, base, altitude, base_text, height_text, half_text, area_text)
    ctx.fit(visual)

    ctx.play(FadeIn(head), Create(whole), run_time=min(0.9, ctx.remaining))
    ctx.play(Create(diagonal), run_time=min(0.7, ctx.remaining))
    ctx.play(Create(half), FadeIn(half_text), run_time=min(0.8, ctx.remaining))
    ctx.play(Create(base), FadeIn(base_text), Create(altitude), FadeIn(height_text),
             run_time=min(0.8, ctx.remaining))
    ctx.play(Indicate(half, color=theme.ACCENT), Indicate(area_text, color=theme.FG),
             run_time=min(0.8, ctx.remaining))
    ctx.finish()
