"""A square of side a + b cut into a², b² and two ab rectangles, the picture behind (a + b)²."""
from __future__ import annotations

import math

from manim import Create, FadeIn, Indicate, Line, Rectangle, VGroup

from ... import theme
from ...ctx import Ctx, label
from ...registry import Param as P, component


def _range(low: float, high: float):
    return lambda value: None if math.isfinite(value) and low <= value <= high else f"must be between {low:g} and {high:g}"


def _title_ok(value: str) -> str | None:
    return None if value.strip() and len(value) <= 60 else "must contain 1 to 60 characters"


def _regions(a: float, b: float) -> tuple[float, float, float]:
    """The four pieces of the big square: a², b² and two copies of a × b. Their sum is (a + b)²."""
    return a * a, b * b, a * b


@component(
    "square_of_sum",
    "A big square of side a + b split into an a² square, a b² square and two a × b rectangles: (a + b)² drawn.",
    {
        "a": P("number", "First length, from 1.4 to 2.6", default=2.0, validator=_range(1.4, 2.6)),
        "b": P("number", "Second length, from 1 to 3", default=1.2, validator=_range(1.0, 3.0)),
        "title": P("string", "Short heading for the picture", default="(a + b)² in four pieces",
                   validator=_title_ok),
    },
    {"a": 2.0, "b": 1.2, "title": "(a + b)² in four pieces"},
    domain="geometry",
)
def square_of_sum(
    ctx: Ctx,
    a: float = 2.0,
    b: float = 1.2,
    title: str = "(a + b)² in four pieces",
) -> None:
    side = a + b
    half = side / 2
    left, bottom = -half, -half

    def at(x: float, y: float) -> tuple[float, float, float]:
        return (left + x, bottom + y + 0.35, 0)

    outline = Rectangle(width=side, height=side, color=theme.FG, stroke_width=5).move_to(at(half, half))
    cut_v = Line(at(a, 0), at(a, side), color=theme.FG, stroke_width=3)
    cut_h = Line(at(0, b), at(side, b), color=theme.FG, stroke_width=3)

    def cell(x: float, y: float, w: float, h: float, color: str) -> Rectangle:
        return Rectangle(width=w, height=h, color=color, fill_color=color, fill_opacity=0.32,
                         stroke_width=3).move_to(at(x + w / 2, y + h / 2))

    big_square = cell(0, b, a, a, theme.ACCENT)      # a², top-left
    small_square = cell(a, 0, b, b, theme.PURPLE)    # b², bottom-right
    rect_bottom = cell(0, 0, a, b, theme.GOOD)       # a × b, bottom-left
    rect_top = cell(a, b, b, a, theme.GOOD)          # a × b, top-right

    head = ctx.heading(title)
    a_top = label("a", 24, theme.FG).move_to(at(a / 2, side + 0.32))
    b_top = label("b", 24, theme.FG).move_to(at(a + b / 2, side + 0.32))
    a_left = label("a", 24, theme.FG).move_to(at(-0.34, b + a / 2))
    b_left = label("b", 24, theme.FG).move_to(at(-0.34, b / 2))
    big_label = label("a²", 30, theme.ACCENT).move_to(at(a / 2, b + a / 2))
    small_label = label("b²", 26, theme.PURPLE).move_to(at(a + b / 2, b / 2))
    rect_labels = VGroup(
        label("ab", 26, theme.GOOD).move_to(at(a / 2, b / 2)),
        label("ab", 26, theme.GOOD).move_to(at(a + b / 2, b + a / 2)),
    )
    formula = label(f"(a + b)² = a² + 2ab + b² = {(a + b) ** 2:.2f}", 28, theme.FG).move_to(
        at(side / 2, -0.62))

    visual = VGroup(head, outline, big_square, small_square, rect_bottom, rect_top, cut_v, cut_h,
                    a_top, b_top, a_left, b_left, big_label, small_label, rect_labels, formula)
    ctx.fit(visual)

    ctx.play(FadeIn(head), Create(outline), run_time=min(0.9, ctx.remaining))
    ctx.play(Create(cut_v), Create(cut_h), run_time=min(0.6, ctx.remaining))
    ctx.play(FadeIn(big_square), FadeIn(big_label), FadeIn(a_top), FadeIn(a_left),
             run_time=min(0.7, ctx.remaining))
    ctx.play(FadeIn(small_square), FadeIn(small_label), FadeIn(b_top), FadeIn(b_left),
             run_time=min(0.7, ctx.remaining))
    ctx.play(FadeIn(rect_bottom), FadeIn(rect_top), FadeIn(rect_labels), run_time=min(0.7, ctx.remaining))
    ctx.play(Indicate(rect_labels, color=theme.GOOD), run_time=min(0.7, ctx.remaining))
    ctx.play(FadeIn(formula), run_time=min(0.6, ctx.remaining))
    ctx.finish()
