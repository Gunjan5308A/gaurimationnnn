"""A circle drawn from its centre: the radius, the area it covers and the length of its boundary."""
from __future__ import annotations

import math

from manim import DOWN, LEFT, RIGHT, Circle, Create, Dot, FadeIn, Indicate, Line, VGroup

from ... import theme
from ...ctx import Ctx, label
from ...registry import Param as P, component


def _range(low: float, high: float):
    return lambda value: None if math.isfinite(value) and low <= value <= high else f"must be between {low:g} and {high:g}"


def _title_ok(value: str) -> str | None:
    return None if value.strip() and len(value) <= 60 else "must contain 1 to 60 characters"


def _measures(radius: float) -> tuple[float, float]:
    """Area and circumference of a circle: plain Python, so the maths can be tested without Manim."""
    return math.pi * radius * radius, 2.0 * math.pi * radius


@component(
    "circle_area",
    "A circle built from its centre, with the radius marked, then the area it covers and the length of its boundary, shown together or one at a time.",
    {
        "radius": P("number", "Radius of the circle, from 1 to 2.4", default=1.6, validator=_range(1.0, 2.4)),
        "show": P("string", "Which measurement to write beside the circle", default="both",
                  choices=["both", "area", "perimeter"]),
        "title": P("string", "Short heading for the picture", default="Area and perimeter of a circle",
                   validator=_title_ok),
    },
    {"radius": 1.6, "show": "both", "title": "Area and perimeter of a circle"},
    domain="geometry",
)
def circle_area(
    ctx: Ctx,
    radius: float = 1.6,
    show: str = "both",
    title: str = "Area and perimeter of a circle",
) -> None:
    area, circumference = _measures(radius)
    head = ctx.heading(title)

    middle = (-2.6, 0.5, 0)
    disc = Circle(radius=radius, color=theme.ACCENT, stroke_width=5).move_to(middle)
    wash = disc.copy().set_stroke(width=0).set_fill(theme.ACCENT, opacity=0.0)
    point = Dot(point=middle, color=theme.ACCENT, radius=0.06)
    spoke = Line(middle, disc.get_right(), color=theme.YELLOW, stroke_width=6)
    spoke_text = label(f"r = {radius:g}", 26, theme.YELLOW).next_to(disc, DOWN, buff=0.18)

    area_on, perimeter_on = show in ("both", "area"), show in ("both", "perimeter")
    area_text = label(f"A = π r² = {area:.2f}", 30, theme.GOOD, width=34, align="left")
    circ_text = label(f"C = 2 π r = {circumference:.2f}", 30, theme.PURPLE, width=34, align="left")
    notes = VGroup(*[t for t, on in ((area_text, area_on), (circ_text, perimeter_on)) if on])
    notes.arrange(DOWN, aligned_edge=LEFT, buff=0.55).next_to(disc, RIGHT, buff=0.7)

    visual = VGroup(head, disc, wash, point, spoke, spoke_text, notes)
    ctx.fit(visual)

    ctx.play(FadeIn(head), run_time=0.6)
    ctx.play(Create(disc), run_time=min(1.1, ctx.remaining))
    ctx.play(FadeIn(point), Create(spoke), FadeIn(spoke_text), run_time=min(0.9, ctx.remaining))
    if area_on:
        ctx.play(wash.animate.set_fill(opacity=0.3), run_time=min(0.7, ctx.remaining))
        ctx.play(FadeIn(area_text, shift=RIGHT * 0.15), run_time=min(0.6, ctx.remaining))
    if perimeter_on:
        ctx.play(Indicate(disc, color=theme.PURPLE, scale_factor=1.05), run_time=min(0.8, ctx.remaining))
        ctx.play(FadeIn(circ_text, shift=RIGHT * 0.15), run_time=min(0.6, ctx.remaining))
    ctx.finish()
