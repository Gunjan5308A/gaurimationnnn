"""A triangle with its base and perpendicular height marked, and the area it covers from ½ b h."""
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
    """Base centred on the origin, apex moved sideways by ``apex_shift``: plain maths, testable without Manim."""
    return ((-base / 2, 0.0), (base / 2, 0.0), (apex_shift, height))


def _polygon_area(vertices: tuple[tuple[float, float], ...]) -> float:
    terms = [
        x1 * y2 - x2 * y1
        for (x1, y1), (x2, y2) in zip(vertices, (*vertices[1:], vertices[0]))
    ]
    return abs(math.fsum(terms)) / 2


@component(
    "triangle_area",
    "A triangle with its base and the perpendicular height above it marked, showing the area ½ b h.",
    {
        "base_length": P("number", "Length of the horizontal base, from 2.8 to 6", default=3.6,
                         validator=_range(2.8, 6.0)),
        "height": P("number", "Perpendicular distance from the base up to the top vertex, from 1.5 to 4", default=2.2,
                    validator=_range(1.5, 4.0)),
        "apex_shift": P("number", "How far the top vertex moves sideways, from -1.2 to 1.2", default=0.0,
                        validator=_range(-1.2, 1.2)),
        "title": P("string", "Short heading for the picture", default="Base, height, area", validator=_title_ok),
    },
    {"base_length": 3.6, "height": 2.2, "apex_shift": 0.0, "title": "Base, height, area"},
    domain="geometry",
)
def triangle_area(
    ctx: Ctx,
    base_length: float = 3.6,
    height: float = 2.2,
    apex_shift: float = 0.0,
    title: str = "Base, height, area",
) -> None:
    bottom_y = -0.7 - 0.75 * max(0.0, height - 2.8)  # extra-tall triangles drop so they clear the heading
    top_y = bottom_y + height
    left_x, right_x = -base_length / 2, base_length / 2
    apex = (apex_shift, top_y)

    tri = Polygon(
        (left_x, bottom_y, 0), (right_x, bottom_y, 0), (*apex, 0),
        color=theme.ACCENT, fill_color=theme.ACCENT, fill_opacity=0.3, stroke_width=4,
    )
    base = Line((left_x, bottom_y, 0), (right_x, bottom_y, 0), color=theme.GOOD, stroke_width=7)
    altitude = DashedLine(apex + (0,), (apex_shift, bottom_y, 0), color=theme.YELLOW, dash_length=0.12,
                          stroke_width=3)
    towards = -1.0 if apex_shift >= 0 else 1.0  # the right-angle square sits inside the triangle
    corner = VGroup(
        Line((apex_shift, bottom_y, 0), (apex_shift + 0.18 * towards, bottom_y, 0), color=theme.MUTED,
             stroke_width=3),
        Line((apex_shift, bottom_y, 0), (apex_shift, bottom_y + 0.18, 0), color=theme.MUTED, stroke_width=3),
    )

    head = ctx.heading(title)
    base_text = label(f"base b = {base_length:g}", 22, theme.GOOD).move_to((0, bottom_y - 0.38, 0))
    height_text = label("h", 24, theme.YELLOW).next_to((apex_shift, (bottom_y + top_y) / 2, 0), RIGHT, buff=0.12)
    area = _polygon_area(_triangle_vertices(base_length, height, apex_shift))
    area_text = label(f"A = ½ b h = {area:.2f}", 28, theme.FG).move_to((0, bottom_y - 1.0, 0))

    visual = VGroup(head, tri, base, altitude, corner, base_text, height_text, area_text)
    ctx.fit(visual)

    ctx.play(FadeIn(head), Create(tri), run_time=min(0.9, ctx.remaining))
    ctx.play(Create(base), FadeIn(base_text), run_time=min(0.7, ctx.remaining))
    ctx.play(Create(altitude), FadeIn(corner), FadeIn(height_text), run_time=min(0.8, ctx.remaining))
    ctx.play(Indicate(base, color=theme.GOOD), Indicate(altitude, color=theme.YELLOW),
             run_time=min(0.8, ctx.remaining))
    ctx.play(FadeIn(area_text), run_time=min(0.6, ctx.remaining))
    ctx.finish()
