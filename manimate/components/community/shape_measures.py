"""A square or rectangle with its sides labelled, showing the area and the perimeter formulas side by side."""
from __future__ import annotations

import math

from manim import RIGHT, Create, FadeIn, Indicate, Line, Rectangle, VGroup

from ... import theme
from ...ctx import Ctx, label
from ...registry import Param as P, component


def _range(low: float, high: float):
    return lambda value: None if math.isfinite(value) and low <= value <= high else f"must be between {low:g} and {high:g}"


def _title_ok(value: str) -> str | None:
    return None if value.strip() and len(value) <= 60 else "must contain 1 to 60 characters"


def _measures(shape: str, length: float, width: float) -> tuple[float, float, float]:
    """(area, perimeter, the vertical edge actually used). A square's vertical edge is its side, whatever was passed."""
    height = length if shape == "square" else width
    return length * height, 2 * (length + height), height


@component(
    "shape_measures",
    "A square or rectangle with its edges labelled, then the area (edge products) and perimeter (edge sum).",
    {
        "shape": P("string", "Which shape to draw", default="rectangle", choices=["square", "rectangle"]),
        "length": P("number", "The bottom edge: a square's side or a rectangle's length, from 1 to 7", default=3.2,
                    validator=_range(1.0, 7.0)),
        "width": P("number", "The vertical edge for a rectangle, from 1 to 4.5; ignored when shape is square",
                   default=2.2, validator=_range(1.0, 4.5)),
        "title": P("string", "Short heading for the picture", default="Area and perimeter", validator=_title_ok),
    },
    {"shape": "rectangle", "length": 3.2, "width": 2.2, "title": "Area and perimeter"},
    domain="geometry",
)
def shape_measures(
    ctx: Ctx,
    shape: str = "rectangle",
    length: float = 3.2,
    width: float = 2.2,
    title: str = "Area and perimeter",
) -> None:
    area, perimeter, height = _measures(shape, length, width)
    square = shape == "square"
    head = ctx.heading(title)

    body = Rectangle(width=length, height=height, color=theme.ACCENT, fill_color=theme.ACCENT,
                     fill_opacity=0.3, stroke_width=5)
    body.move_to((0, min(0.9, 2.9 - height / 2), 0))  # tall shapes drop so they clear the heading
    corners = VGroup(*[
        VGroup(
            Line((x, y, 0), (x + 0.2 * sx, y, 0), color=theme.MUTED, stroke_width=3),
            Line((x, y, 0), (x, y + 0.2 * sy, 0), color=theme.MUTED, stroke_width=3),
        )
        for x, y, sx, sy in [
            (body.get_left()[0], body.get_bottom()[1], 1, 1),
            (body.get_right()[0], body.get_bottom()[1], -1, 1),
            (body.get_right()[0], body.get_top()[1], -1, -1),
            (body.get_left()[0], body.get_top()[1], 1, -1),
        ]
    ])
    edge_text = (
        label(f"side s = {length:g}", 22, theme.GOOD).move_to(body.get_bottom() + (0, -0.4, 0))
        if square else
        VGroup(
            label(f"length l = {length:g}", 22, theme.GOOD).move_to(body.get_bottom() + (0, -0.4, 0)),
            label(f"width w = {width:g}", 22, theme.PURPLE).next_to(body, RIGHT, buff=0.22),
        )
    )
    below = body.get_bottom()
    area_text = label(f"A = {'s²' if square else 'l × w'} = {area:.2f}", 28, theme.FG).move_to(
        below + (0, -1.0, 0))
    perimeter_text = label(
        f"P = {'4s' if square else '2(l + w)'} = {perimeter:.2f}", 28, theme.FG).move_to(
        below + (0, -1.7, 0))

    visual = VGroup(head, body, corners, edge_text, area_text, perimeter_text)
    ctx.fit(visual)

    ctx.play(FadeIn(head), Create(body), run_time=min(0.9, ctx.remaining))
    ctx.play(FadeIn(corners), FadeIn(edge_text), run_time=min(0.7, ctx.remaining))
    ctx.play(Indicate(body, color=theme.ACCENT, scale_factor=1.04), run_time=min(0.7, ctx.remaining))
    ctx.play(FadeIn(area_text), run_time=min(0.6, ctx.remaining))
    ctx.play(FadeIn(perimeter_text), run_time=min(0.6, ctx.remaining))
    ctx.finish()
