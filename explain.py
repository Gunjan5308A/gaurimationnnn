"""
explain.py
==========

A self-contained Manim explainer for the Gaurimation repository.

It visually explains:
  * what the repo does (topic -> animated explainer video),
  * the repository layout (folder tree),
  * the end-to-end data flow / main pipeline
        Planner -> Storyboard -> Renderer -> Voiceover -> Muxer,
  * how the storyboard JSON drives rendering,
  * how the engine reads / validates JSON,
  * how a text model (LLM) generates a video,
  * why it is cheaper than a diffusion-model video generator,
  * the math behind the 3 to 8 minute target length.

Every scene is written with plain Manim primitives (no repo components),
so you can render any scene on its own:

    manim -p -ql explain.py TitleScene
    manim -p -ql explain.py PipelineFlowScene

To render the whole explainer back-to-back, render each scene in order
or copy the desired scenes into a single `Scene` subclass.

Author: generated for Gaurimation
"""

from __future__ import annotations

from manim import *


# ---------------------------------------------------------------------------
# Colour palette (kept consistent across scenes)
# ---------------------------------------------------------------------------
C_BG      = "#0b1021"   # deep navy background
C_PANEL   = "#141b2d"   # card / panel background
C_PRIMARY = "#38bdf8"   # sky blue  - pipeline / flow
C_SECONDARY = "#818cf8" # indigo    - LLM / text model
C_SUCCESS = "#4ade80"   # green     - renderer / output
C_WARN    = "#fbbf24"   # amber     - json / validation
C_ERROR   = "#f87171"   # red       - diffusion / expensive
C_TEXT    = "#e2e8f0"   # off-white
C_MUTED   = "#94a3b8"   # slate

MANIM_GREEN = "#00c853"
MANIM_BLUE  = "#2563eb"


def set_dark_style(scene: Scene) -> None:
    """Apply the dark theme to a scene."""
    scene.camera.background_color = C_BG


def header(scene: Scene, title: str, subtitle: str = "") -> VGroup:
    """Create a consistent page header."""
    t = Text(title, font_size=38, weight=BOLD, color=C_TEXT)
    t.to_edge(UP, buff=0.45).to_edge(LEFT, buff=0.6)
    group = VGroup(t)
    if subtitle:
        s = Text(subtitle, font_size=22, color=C_MUTED)
        s.next_to(t, DOWN, buff=0.18).align_to(t, LEFT)
        group.add(s)
    line = Line(LEFT, RIGHT).set_width(config.frame_width - 1.2)
    line.set_color(C_PRIMARY).set_stroke(width=2)
    line.next_to(group, DOWN, buff=0.2).to_edge(LEFT, buff=0.6)
    scene.add(group, line)
    return group


def card(
    width: float = 5.0,
    height: float = 3.0,
    fill_color: str = C_PANEL,
    stroke_color: str = C_MUTED,
    corner_radius: float = 0.25,
) -> RoundedRectangle:
    return RoundedRectangle(
        width=width,
        height=height,
        corner_radius=corner_radius,
        fill_color=fill_color,
        fill_opacity=0.9,
        stroke_color=stroke_color,
        stroke_width=2,
    )


def label(text: str, font_size: int = 20, color: str = C_TEXT) -> Text:
    return Text(text, font_size=font_size, color=color, weight=NORMAL)


def title_badge(text: str, color: str = C_PRIMARY) -> VGroup:
    """Small pill-shaped badge used as a stage tag."""
    box = RoundedRectangle(
        width=2.6, height=0.5, corner_radius=0.25,
        fill_color=color, fill_opacity=0.25,
        stroke_color=color, stroke_width=2,
    )
    txt = Text(text, font_size=16, color=color, weight=BOLD)
    txt.move_to(box.get_center())
    return VGroup(box, txt)


def make_arrow(start: Mobject, end: Mobject, color: str = C_PRIMARY,
               buff: float = 0.15, stroke_width: int = 4) -> Arrow:
    return Arrow(
        start.get_right(), end.get_left(),
        buff=buff, color=color, stroke_width=stroke_width,
        tip_length=0.25,
    )


# ===========================================================================
# SCENE 1 — Title
# ===========================================================================
class TitleScene(Scene):
    def construct(self):
        set_dark_style(self)

        # Logo mark
        dot = Dot(radius=0.18, color=C_PRIMARY)
        ring = Circle(radius=0.5, color=C_SECONDARY).set_stroke(width=4)
        logo = VGroup(ring, dot)
        logo.move_to(UP * 1.6)

        title = Text("Gaurimation", font_size=72, weight=BOLD, color=C_TEXT)
        title.next_to(logo, DOWN, buff=0.6)

        sub = Text(
            "From a text topic to an animated explainer video",
            font_size=28,
            color=C_MUTED,
        )
        sub.next_to(title, DOWN, buff=0.4)

        tag = Text("Manim Explainer  ·  Repo walk-through & pipeline", font_size=20, color=C_PRIMARY)
        tag.next_to(sub, DOWN, buff=0.7)

        self.play(FadeIn(logo, shift=UP * 0.3), run_time=0.8)
        self.play(Write(title), run_time=1.2)
        self.play(FadeIn(sub, shift=UP * 0.2), run_time=0.8)
        self.play(FadeIn(tag, shift=UP * 0.2), run_time=0.6)
        self.wait(2.5)

        # Transition hint
        hint = Text("Next: what the repo actually does  →", font_size=20, color=C_MUTED)
        hint.to_edge(DOWN, buff=0.6)
        self.play(FadeIn(hint, shift=UP * 0.2), run_time=0.6)
        self.wait(1.5)
        self.play(*[FadeOut(mob) for mob in self.mobjects])


# ===========================================================================
# SCENE 2 — What Gaurimation does (one-liner + outcome)
# ===========================================================================
class WhatItDoesScene(Scene):
    def construct(self):
        set_dark_style(self)
        header(self, "What Gaurimation does", "Turn a plain-text topic into a short animated explainer video")

        # Left side: input topic
        in_card = card(width=5.2, height=3.4)
        in_title = Text("INPUT", font_size=16, color=C_PRIMARY, weight=BOLD)
        in_title.next_to(in_card.get_top(), DOWN, buff=0.25).align_to(in_card, LEFT).shift(RIGHT * 0.3)
        in_text = Text(
            '"How a synchronous motor works"',
            font_size=22,
            color=C_TEXT,
            line_spacing=1.4,
        )
        in_text.move_to(in_card.get_center())

        # Arrow
        arrow = Arrow(LEFT * 0.2, RIGHT * 0.2, color=C_SUCCESS, stroke_width=6, tip_length=0.3)
        arrow.move_to(ORIGIN)

        # Right side: output video
        out_card = card(width=5.2, height=3.4, fill_color="#0b2e1a", stroke_color=C_SUCCESS)
        out_title = Text("OUTPUT", font_size=16, color=C_SUCCESS, weight=BOLD)
        out_title.next_to(out_card.get_top(), DOWN, buff=0.25).align_to(out_card, LEFT).shift(RIGHT * 0.3)
        out_text = Text(
            "final_vid.mp4\n\n(title card → scenes → narration → muxed video)",
            font_size=20,
            color=C_SUCCESS,
            line_spacing=1.4,
        )
        out_text.move_to(out_card.get_center())

        in_card.move_to(LEFT * 3.6)
        out_card.move_to(RIGHT * 3.6)
        arrow.move_to(ORIGIN)

        self.play(Create(in_card), Write(in_title), FadeIn(in_text), run_time=1.0)
        self.play(GrowArrow(arrow), run_time=0.8)
        self.play(Create(out_card), Write(out_title), FadeIn(out_text), run_time=1.0)
        self.wait(2.5)

        # Key idea banner
        banner = Rectangle(width=11, height=1.0, fill_color=C_SECONDARY, fill_opacity=0.15,
                           stroke_color=C_SECONDARY, stroke_width=2)
        banner.to_edge(DOWN, buff=0.5)
        banner_txt = Text(
            "No cameras, no actors, no keyframes by hand — just text in, animated video out.",
            font_size=20,
            color=C_SECONDARY,
        )
        banner_txt.move_to(banner.get_center())
        self.play(FadeIn(banner), Write(banner_txt), run_time=0.8)
        self.wait(2.5)
        self.play(*[FadeOut(mob) for mob in self.mobjects])


# ===========================================================================
# SCENE 3 — Repository layout (folder tree)
# ===========================================================================
class RepoLayoutScene(Scene):
    def construct(self):
        set_dark_style(self)
        header(self, "Repository layout", "Where each piece of the pipeline lives")

        root = Text("Gaurimation/", font_size=20, color=C_TEXT, weight=BOLD)
        root.move_to(LEFT * 5 + UP * 2.6)

        lines = [
            ("├── app.py", "Streamlit UI (thin layer over the pipeline)", C_MUTED),
            ("├── catalog.json", "Generated component catalog (what scenes can render)", C_MUTED),
            ("├── config.py", "Legacy LLM provider config", C_MUTED),
            ("├── pipeline/", "Modular agentic pipeline (orchestrator + stages)", C_PRIMARY),
            ("│   ├── orchestrator.py", "run_pipeline() threads context through stages", C_PRIMARY),
            ("│   └── stages/", "planner, storyboard, renderer, voiceover, muxer", C_PRIMARY),
            ("├── llm/", "Inference layer: async client, retries, cache, rate limits", C_SECONDARY),
            ("├── core/", "Rendering service: Manim wrapper + ffmpeg + cache", C_SUCCESS),
            ("├── agent/", "Agentic prompts: plan / storyboard / repair", C_SECONDARY),
            ("├── manimate/", "Manim component library (rendering target)", C_SUCCESS),
            ("├── examples/", "Example storyboard JSON + viz demos", C_WARN),
            ("└── media/", "Rendered output media (final_vid.mp4)", C_SUCCESS),
        ]

        y = 1.9
        groups = []
        for line, desc, color in lines:
            g = VGroup()
            code = Text(line, font_size=16, color=color, font="Consolas")
            desc_txt = Text(desc, font_size=14, color=C_MUTED)
            desc_txt.next_to(code, RIGHT, buff=0.4).align_to(code, UP)
            g.add(code, desc_txt)
            g.move_to(LEFT * 4.8 + UP * y)
            g.align_to(root, LEFT)
            groups.append(g)
            y -= 0.42

        self.play(Write(root), run_time=0.5)
        for g in groups:
            self.play(FadeIn(g, shift=RIGHT * 0.2), run_time=0.12)

        # Callout: the three problems this version fixes
        fix_card = card(width=10.5, height=1.9, fill_color="#1b1f33", stroke_color=C_PRIMARY)
        fix_card.to_edge(DOWN, buff=0.4)
        fix_title = Text("What this restructure fixes", font_size=16, color=C_PRIMARY, weight=BOLD)
        fix_title.next_to(fix_card.get_top(), DOWN, buff=0.18).align_to(fix_card, LEFT).shift(RIGHT * 0.3)

        fixes = [
            ("Slow inference", "render cache, concurrent scenes, async LLM, per-stage routing"),
            ("Rate limiting", "token bucket, backoff, circuit breaker, provider fallback A->B"),
            ("Messy codebase", "core/ rendering, llm/ inference, agent/ prompts, pipeline/ stages"),
        ]
        fix_rows = VGroup()
        for name, detail in fixes:
            n = Text(name + ":", font_size=14, color=C_TEXT, weight=BOLD)
            d = Text(detail, font_size=13, color=C_MUTED)
            row = VGroup(n, d).arrange(RIGHT, buff=0.2, aligned_edge=UP)
            fix_rows.add(row)
        fix_rows.arrange(DOWN, buff=0.18, aligned_edge=LEFT)
        fix_rows.next_to(fix_title, DOWN, buff=0.18).align_to(fix_title, LEFT)

        self.wait(1.0)
        self.play(FadeIn(fix_card), Write(fix_title), FadeIn(fix_rows, shift=RIGHT * 0.2), run_time=0.8)
        self.wait(3.5)
        self.play(*[FadeOut(mob) for mob in self.mobjects])


# ===========================================================================
# SCENE 4 — Pipeline flow (5 stages)
# ===========================================================================
class PipelineFlowScene(Scene):
    def construct(self):
        set_dark_style(self)
        header(self, "The main pipeline", "Five pluggable stages, one shared PipelineContext")

        stages = [
            ("1 · Planner", "topic → lesson plan", "LLM", C_SECONDARY),
            ("2 · Storyboard", "plan → storyboard JSON", "LLM + validate", C_SECONDARY),
            ("3 · Renderer", "scenes → scene MP4s", "Manim (cached)", C_SUCCESS),
            ("4 · Voiceover", "scenes → narration WAV", "gTTS (optional)", C_WARN),
            ("5 · Muxer", "videos + audio → final_vid.mp4", "ffmpeg", C_PRIMARY),
        ]

        cards = []
        x_start = -4.8
        gap = 2.55
        for i, (name, desc, tech, color) in enumerate(stages):
            c = card(width=2.15, height=2.9, stroke_color=color)
            badge = title_badge(name.split(" · ")[1].title(), color)
            badge.next_to(c.get_top(), DOWN, buff=0.12)
            nm = Text(name.split(" · ")[0], font_size=15, color=color, weight=BOLD)
            nm.next_to(badge, DOWN, buff=0.12)
            dc = Text(desc, font_size=12.5, color=C_TEXT, line_spacing=1.2)
            dc.width = 1.95
            dc.move_to(c.get_center() + DOWN * 0.1)
            tc = Text(tech, font_size=11, color=C_MUTED)
            tc.next_to(c.get_bottom(), UP, buff=0.12)
            group = VGroup(c, badge, nm, dc, tc)
            group.move_to(LEFT * 4.8 + RIGHT * (i * gap) + UP * 0.2)
            cards.append(group)

        arrows = []
        for i in range(len(cards) - 1):
            ar = make_arrow(cards[i], cards[i + 1], color=C_PRIMARY, buff=0.05)
            arrows.append(ar)

        # Context shared box below
        ctx = card(width=10.2, height=1.15, fill_color="#1b1f33", stroke_color=C_PRIMARY)
        ctx.move_to(DOWN * 2.9)
        ctx_title = Text("PipelineContext — shared state", font_size=14, color=C_PRIMARY, weight=BOLD)
        ctx_title.next_to(ctx.get_top(), DOWN, buff=0.1)
        ctx_fields = Text(
            "topic · plan · storyboard · scenes · scene_videos · narration_path · scene_seconds · final_video",
            font_size=11.5,
            color=C_MUTED,
        )
        ctx_fields.next_to(ctx_title, DOWN, buff=0.12)
        ctx_group = VGroup(ctx, ctx_title, ctx_fields)

        # Show stages, then arrows, then shared context
        for c in cards:
            self.play(FadeIn(c, shift=UP * 0.2), run_time=0.25)
        for ar in arrows:
            self.play(GrowArrow(ar), run_time=0.25)
        self.play(FadeIn(ctx_group, shift=UP * 0.2), run_time=0.7)

        # Light connectors to show context is shared (subtle)
        links = VGroup()
        for c in cards:
            links.add(DashedLine(c.get_bottom(), ctx.get_top(), color=C_MUTED, stroke_width=1, dash_length=0.08))
        self.play(Create(links), run_time=0.6)
        self.wait(3.0)

        self.play(ctx.animate.set_stroke(color=C_SUCCESS, width=3), run_time=0.35)
        self.play(ctx.animate.set_stroke(color=C_PRIMARY, width=2), run_time=0.35)
        self.wait(1.5)
        self.play(*[FadeOut(mob) for mob in self.mobjects])


# ===========================================================================
# SCENE 5 — Stage detail cards (what each stage does)
# ===========================================================================
class StageDetailsScene(Scene):
    def construct(self):
        set_dark_style(self)
        header(self, "What each stage does", "Input → process → output for every pipeline stage")

        stage_data = [
            {
                "name": "Planner",
                "color": C_SECONDARY,
                "in": 'topic: "How a motor works"',
                "do": "LLM writes a lesson plan (sections + key points)",
                "out": "plan (plain text)",
            },
            {
                "name": "Storyboard",
                "color": C_SECONDARY,
                "in": "plan (text)",
                "do": "LLM produces storyboard JSON; validator repairs it (up to 2 attempts)",
                "out": "storyboard.json (validated)",
            },
            {
                "name": "Renderer",
                "color": C_SUCCESS,
                "in": "storyboard scenes",
                "do": "Manim renders each scene to MP4; exact-hash cache skips re-renders; runs concurrently",
                "out": "scene_00.mp4, scene_01.mp4, …",
            },
            {
                "name": "Voiceover",
                "color": C_WARN,
                "in": "scenes + narration text",
                "do": "gTTS synthesises narration; optional, can be disabled",
                "out": "narration.wav",
            },
            {
                "name": "Muxer",
                "color": C_PRIMARY,
                "in": "scene MP4s [+ narration.wav]",
                "do": "ffmpeg concatenates scenes and muxes the audio track",
                "out": "final_vid.mp4",
            },
        ]

        cols = 3
        cw, ch = 3.7, 2.5
        gx, gy = 0.3, 0.35
        groups = []
        for i, sd in enumerate(stage_data):
            r, c = divmod(i, cols)
            x = -3.9 + c * (cw + gx)
            y = 1.7 - r * (ch + gy)

            card_m = card(width=cw, height=ch, stroke_color=sd["color"])
            nm = Text(sd["name"], font_size=16, color=sd["color"], weight=BOLD)
            nm.next_to(card_m.get_top(), DOWN, buff=0.12).align_to(card_m, LEFT).shift(RIGHT * 0.2)
            inn = Text("IN: " + sd["in"], font_size=10, color=C_MUTED, font="Consolas")
            inn.next_to(nm, DOWN, buff=0.12).align_to(nm, LEFT)
            doo = Text(sd["do"], font_size=11.5, color=C_TEXT, line_spacing=1.2)
            doo.width = cw - 0.5
            doo.next_to(inn, DOWN, buff=0.18).align_to(inn, LEFT)
            out = Text("OUT: " + sd["out"], font_size=10, color=sd["color"], weight=BOLD, font="Consolas")
            out.next_to(card_m.get_bottom(), UP, buff=0.12).align_to(card_m, LEFT).shift(RIGHT * 0.2)

            group = VGroup(card_m, nm, inn, doo, out)
            group.move_to(RIGHT * x + UP * y)
            groups.append(group)

        for g in groups:
            self.play(FadeIn(g, shift=UP * 0.2), run_time=0.2)
        self.wait(3.0)

        note = Text("Stages are pluggable: reorder or add them in pipeline/orchestrator.py",
                    font_size=15, color=C_PRIMARY)
        note.to_edge(DOWN, buff=0.35)
        self.play(FadeIn(note), run_time=0.5)
        self.wait(2.5)
        self.play(*[FadeOut(mob) for mob in self.mobjects])


# ===========================================================================
# SCENE 6 — JSON storyboard (what it looks like)
# ===========================================================================
class JsonStoryboardScene(Scene):
    def construct(self):
        set_dark_style(self)
        header(self, "How JSON helps rendering", "The storyboard JSON is the contract between the LLM and the renderer")

        # Left: raw JSON (styled as code block)
        json_card = card(width=6.4, height=5.6, fill_color="#0d1426", stroke_color=C_WARN)
        json_card.move_to(LEFT * 3.3)
        json_title = Text("storyboard.json", font_size=17, color=C_WARN, weight=BOLD)
        json_title.next_to(json_card.get_top(), DOWN, buff=0.14).align_to(json_card, LEFT).shift(RIGHT * 0.25)

        json_lines = [
            ("{", C_MUTED),
            ('  "title": "How a synchronous motor works",', C_TEXT),
            ('  "scenes": [', C_TEXT),
            ('    {', C_MUTED),
            ('      "component": "title_card",', C_SECONDARY),
            ('      "params": {"title": "...", "subtitle": "..."},', C_MUTED),
            ('      "narration": "A synchronous motor..."', C_SUCCESS),
            ('    },', C_MUTED),
            ('    {', C_MUTED),
            ('      "component": "ac_waveform",', C_SECONDARY),
            ('      "params": {"phases": 3, "frequency_hz": 50},', C_MUTED),
            ('      "narration": "Three AC currents..."', C_SUCCESS),
            ('    }', C_MUTED),
            ("  ]", C_TEXT),
            ("}", C_MUTED),
        ]
        json_group = VGroup(*[Text(line, font_size=12, color=color, font="Consolas") for line, color in json_lines])
        json_group.arrange(DOWN, buff=0.1, aligned_edge=LEFT)
        json_group.next_to(json_title, DOWN, buff=0.25).align_to(json_card, LEFT).shift(RIGHT * 0.25)

        # Right: what each field means
        expl_card = card(width=6.4, height=5.6, fill_color=C_PANEL, stroke_color=C_SUCCESS)
        expl_card.move_to(RIGHT * 3.3)
        expl_title = Text("What the engine reads", font_size=17, color=C_SUCCESS, weight=BOLD)
        expl_title.next_to(expl_card.get_top(), DOWN, buff=0.14).align_to(expl_card, LEFT).shift(RIGHT * 0.25)

        expl_items = [
            ("title", "video title", C_TEXT),
            ("scenes", "ordered list of scenes", C_TEXT),
            ("component", "which Manim component to render", C_SECONDARY),
            ("params", "settings passed to that component", C_SECONDARY),
            ("narration", "voice-over text for the scene", C_SUCCESS),
        ]
        expl_rows = VGroup()
        for name, desc, color in expl_items:
            nm = Text(name, font_size=14, color=color, weight=BOLD, font="Consolas")
            dc = Text(desc, font_size=13, color=C_MUTED)
            row = VGroup(nm, dc).arrange(DOWN, buff=0.08, aligned_edge=LEFT)
            expl_rows.add(row)
        expl_rows.arrange(DOWN, buff=0.28, aligned_edge=LEFT)
        expl_rows.next_to(expl_title, DOWN, buff=0.35).align_to(expl_title, LEFT)

        self.play(Create(json_card), Write(json_title), run_time=0.6)
        self.play(FadeIn(json_group, shift=RIGHT * 0.2), run_time=0.8)
        self.play(Create(expl_card), Write(expl_title), run_time=0.6)
        self.play(FadeIn(expl_rows, shift=RIGHT * 0.2), run_time=0.8)
        self.wait(4.0)

        # Why JSON matters banner
        banner = Rectangle(width=11, height=1.0, fill_color=C_WARN, fill_opacity=0.12,
                           stroke_color=C_WARN, stroke_width=2)
        banner.to_edge(DOWN, buff=0.5)
        banner_txt = Text(
            "JSON is language-free: the LLM writes it, the renderer reads it — no code coupling between them.",
            font_size=18,
            color=C_WARN,
            weight=BOLD,
        )
        banner_txt.move_to(banner.get_center())
        self.play(FadeIn(banner), Write(banner_txt), run_time=0.8)
        self.wait(3.0)
        self.play(*[FadeOut(mob) for mob in self.mobjects])


# ===========================================================================
# SCENE 7 — How the engine reads JSON
# ===========================================================================
class EngineReadsJsonScene(Scene):
    def construct(self):
        set_dark_style(self)
        header(self, "How the engine reads JSON", "Parse → validate → render, with bounded repair")

        steps = [
            ("1. PARSE", "Scrape JSON from the LLM response\n(code fences or raw object)", C_SECONDARY),
            ("2. VALIDATE", "Check against the component catalog\n(known component + valid params)", C_WARN),
            ("3. REPAIR", "If invalid, ask the LLM to fix it\n(max 2 repair attempts)", C_WARN),
            ("4. RENDER", "Pass each scene to Manim with its params", C_SUCCESS),
        ]

        cards = []
        y_start = 1.6
        gap = 1.05
        for i, (name, desc, color) in enumerate(steps):
            c = card(width=4.6, height=1.7, stroke_color=color)
            nm = Text(name, font_size=16, color=color, weight=BOLD)
            nm.next_to(c.get_top(), DOWN, buff=0.14).align_to(c, LEFT).shift(RIGHT * 0.25)
            dc = Text(desc, font_size=12.5, color=C_TEXT, line_spacing=1.25)
            dc.width = 4.1
            dc.move_to(c.get_center() + DOWN * 0.1)
            group = VGroup(c, nm, dc)
            group.move_to(ORIGIN + UP * (y_start - i * gap))
            cards.append(group)

        arrows = []
        for i in range(len(cards) - 1):
            ar = Arrow(cards[i].get_bottom(), cards[i + 1].get_top(),
                       buff=0.12, color=C_PRIMARY, stroke_width=4, tip_length=0.25)
            arrows.append(ar)

        # Catalogue reference on the right
        cat = card(width=4.8, height=3.6, fill_color="#0d1426", stroke_color=C_MUTED)
        cat.move_to(RIGHT * 4.2 + UP * 0.2)
        cat_title = Text("catalog.json (excerpt)", font_size=14, color=C_MUTED, weight=BOLD, font="Consolas")
        cat_title.next_to(cat.get_top(), DOWN, buff=0.12).align_to(cat, LEFT).shift(RIGHT * 0.2)
        cat_lines = [
            "bar_chart",
            "  labels[], values[], unit",
            "ac_waveform",
            "  phases, frequency_hz",
            "rotating_field",
            "  poles, frequency_hz",
            "synchronous_motor",
            "  poles, frequency_hz",
        ]
        cat_group = VGroup(*[Text(cl, font_size=11, color=C_TEXT, font="Consolas") for cl in cat_lines])
        cat_group.arrange(DOWN, buff=0.1, aligned_edge=LEFT)
        cat_group.next_to(cat_title, DOWN, buff=0.25).align_to(cat_title, LEFT)

        for c in cards:
            self.play(FadeIn(c, shift=LEFT * 0.2), run_time=0.25)
        for ar in arrows:
            self.play(GrowArrow(ar), run_time=0.2)
        self.play(Create(cat), Write(cat_title), FadeIn(cat_group, shift=RIGHT * 0.2), run_time=0.8)
        self.wait(2.5)

        loop_note = Text("Invalid? -> repair (max 2 attempts) -> then render", font_size=14, color=C_ERROR, weight=BOLD)
        loop_note.to_edge(DOWN, buff=0.5)
        self.play(Write(loop_note), run_time=0.7)
        self.wait(2.5)
        self.play(*[FadeOut(mob) for mob in self.mobjects])


# ===========================================================================
# SCENE 8 — Text model generates a video (end-to-end flow)
# ===========================================================================
class TextModelToVideoScene(Scene):
    def construct(self):
        set_dark_style(self)
        header(self, "How a text model generates a video", "LLM + Manim: no pixels are generated by the model")

        # Step boxes with arrows
        steps = [
            ("USER", "topic text", C_TEXT),
            ("LLM", "plan + storyboard JSON", C_SECONDARY),
            ("ENGINE", "validate + pick components", C_WARN),
            ("MANIM", "render vector scenes", C_SUCCESS),
            ("MUXER", "concat + audio -> mp4", C_PRIMARY),
        ]

        boxes = []
        x_positions = [-5.2, -2.6, 0.0, 2.6, 5.2]
        for i, (name, desc, color) in enumerate(steps):
            b = card(width=2.2, height=1.8, stroke_color=color)
            nm = Text(name, font_size=14, color=color, weight=BOLD)
            nm.next_to(b.get_top(), DOWN, buff=0.12)
            dc = Text(desc, font_size=11, color=C_TEXT, line_spacing=1.25)
            dc.width = 1.9
            dc.move_to(b.get_center() + DOWN * 0.15)
            group = VGroup(b, nm, dc)
            group.move_to(RIGHT * x_positions[i] + UP * 0.8)
            boxes.append(group)

        arrows = []
        for i in range(len(boxes) - 1):
            ar = Arrow(boxes[i].get_right(), boxes[i + 1].get_left(),
                       buff=0.08, color=C_PRIMARY, stroke_width=3, tip_length=0.18)
            arrows.append(ar)

        for b in boxes:
            self.play(FadeIn(b, shift=UP * 0.3), run_time=0.25)
        for ar in arrows:
            self.play(GrowArrow(ar), run_time=0.25)
        self.wait(2.5)

        # Key contrast: LLM writes JSON, not frames
        contrast = card(width=10.5, height=1.9, fill_color="#1b1f33", stroke_color=C_SECONDARY)
        contrast.to_edge(DOWN, buff=0.6)
        c_title = Text("The text model never touches pixels", font_size=17, color=C_SECONDARY, weight=BOLD)
        c_title.next_to(contrast.get_top(), DOWN, buff=0.14).align_to(contrast, LEFT).shift(RIGHT * 0.3)
        c_txt = Text(
            "It only writes text (plan + JSON). Manim turns that text into vector animation — "
            "cheap, exact, and re-renderable from cache.",
            font_size=15,
            color=C_TEXT,
            line_spacing=1.3,
        )
        c_txt.width = 9.9
        c_txt.move_to(contrast.get_center() + DOWN * 0.15)
        self.play(FadeIn(contrast), Write(c_title), FadeIn(c_txt, shift=UP * 0.2), run_time=0.9)
        self.wait(4.0)
        self.play(*[FadeOut(mob) for mob in self.mobjects])


# ===========================================================================
# SCENE 9 — Cheaper than diffusion (comparison)
# ===========================================================================
class CostComparisonScene(Scene):
    def construct(self):
        set_dark_style(self)
        header(self, "Why it is cheaper than a diffusion model", "Compare compute cost per second of video")

        # Left: Gaurimation (text model + Manim)
        left = card(width=5.2, height=4.8, fill_color="#0b2e1a", stroke_color=C_SUCCESS)
        left.move_to(LEFT * 3.4)
        lt = Text("Gaurimation", font_size=20, color=C_SUCCESS, weight=BOLD)
        lt.next_to(left.get_top(), DOWN, buff=0.16)
        l_sub = Text("text model + vector render", font_size=13, color=C_MUTED)
        l_sub.next_to(lt, DOWN, buff=0.1)
        l_items = [
            ("LLM writes plan + JSON", "small text request, cheap"),
            ("Manim renders vectors", "math-based, CPU-friendly"),
            ("Render cache", "same scene hash = reuse"),
            ("Parallel scenes", "renders across workers"),
        ]
        l_rows = VGroup()
        for name, val, color in [(a, b, C_SUCCESS) for a, b in l_items]:
            nm = Text("- " + name, font_size=13, color=C_TEXT)
            vl = Text(val, font_size=12, color=color)
            row = VGroup(nm, vl).arrange(DOWN, buff=0.05, aligned_edge=LEFT)
            l_rows.add(row)
        l_rows.arrange(DOWN, buff=0.25, aligned_edge=LEFT)
        l_rows.next_to(l_sub, DOWN, buff=0.35).align_to(left, LEFT).shift(RIGHT * 0.35)

        # Right: diffusion model
        right = card(width=5.2, height=4.8, fill_color="#2e0b0b", stroke_color=C_ERROR)
        right.move_to(RIGHT * 3.4)
        rt = Text("Diffusion video model", font_size=20, color=C_ERROR, weight=BOLD)
        rt.next_to(right.get_top(), DOWN, buff=0.16)
        r_sub = Text("generates pixels frame by frame", font_size=13, color=C_MUTED)
        r_sub.next_to(rt, DOWN, buff=0.1)
        r_items = [
            ("Diffusion per frame", "many denoise steps"),
            ("24-60 fps", "thousands of GPU passes"),
            ("No structural cache", "re-generate to change"),
            ("Heavy compute", "large VRAM, long runs"),
        ]
        r_rows = VGroup()
        for name, val in r_items:
            nm = Text("- " + name, font_size=13, color=C_TEXT)
            vl = Text(val, font_size=12, color=C_ERROR)
            row = VGroup(nm, vl).arrange(DOWN, buff=0.05, aligned_edge=LEFT)
            r_rows.add(row)
        r_rows.arrange(DOWN, buff=0.25, aligned_edge=LEFT)
        r_rows.next_to(r_sub, DOWN, buff=0.35).align_to(right, LEFT).shift(RIGHT * 0.35)

        vs = Text("VS", font_size=30, color=C_MUTED, weight=BOLD)
        vs.move_to(ORIGIN + UP * 0.3)

        self.play(Create(left), Write(lt), Write(l_sub), run_time=0.6)
        self.play(Create(right), Write(rt), Write(r_sub), run_time=0.6)
        self.play(Write(vs), run_time=0.4)
        self.play(FadeIn(l_rows, shift=LEFT * 0.2), run_time=0.6)
        self.play(FadeIn(r_rows, shift=RIGHT * 0.2), run_time=0.6)
        self.wait(3.5)

        # Verdict banner
        banner = Rectangle(width=11, height=1.1, fill_color=C_SUCCESS, fill_opacity=0.15,
                           stroke_color=C_SUCCESS, stroke_width=2)
        banner.to_edge(DOWN, buff=0.5)
        b_txt = Text(
            "Same explanation, far fewer GPU seconds — text-model planning + vector rendering wins on cost.",
            font_size=17,
            color=C_SUCCESS,
            weight=BOLD,
        )
        b_txt.move_to(banner.get_center())
        self.play(FadeIn(banner), Write(b_txt), run_time=0.9)
        self.wait(3.5)
        self.play(*[FadeOut(mob) for mob in self.mobjects])


# ===========================================================================
# SCENE 10 — Target length math (3 to 8 minutes)
# ===========================================================================
class TargetLengthScene(Scene):
    def construct(self):
        set_dark_style(self)
        header(self, "Target video length: 3 to 8 minutes", "How many scenes × seconds per scene")

        # Formula
        formula = Text(
            "total seconds = scenes x seconds per scene",
            font_size=30,
            color=C_TEXT,
        )
        formula.move_to(UP * 2.6)

        # Three target examples
        examples = [
            ("3 minutes", "180 s", "23 scenes x 8 s", C_SUCCESS),
            ("5 minutes", "300 s", "38 scenes x 8 s", C_PRIMARY),
            ("8 minutes", "480 s", "60 scenes x 8 s", C_SECONDARY),
        ]

        cards = []
        for i, (label_txt, total, breakdown, color) in enumerate(examples):
            c = card(width=3.2, height=2.4, stroke_color=color)
            lb = Text(label_txt, font_size=18, color=color, weight=BOLD)
            lb.next_to(c.get_top(), DOWN, buff=0.14)
            tt = Text(total, font_size=32, color=C_TEXT, weight=BOLD)
            tt.move_to(c.get_center() + UP * 0.2)
            bt = Text(breakdown, font_size=13, color=C_MUTED)
            bt.move_to(c.get_center() + DOWN * 0.5)
            group = VGroup(c, lb, tt, bt)
            group.move_to(LEFT * 4.0 + RIGHT * (i * 4.0) + UP * 0.2)
            cards.append(group)

        for c in cards:
            self.play(FadeIn(c, shift=UP * 0.3), run_time=0.3)
        self.play(Write(formula), run_time=0.8)
        self.wait(2.5)

        # Default seconds per scene note
        note = card(width=10.5, height=1.5, fill_color="#1b1f33", stroke_color=C_WARN)
        note.to_edge(DOWN, buff=0.6)
        n_title = Text("Default: 8 seconds per scene", font_size=15, color=C_WARN, weight=BOLD)
        n_title.next_to(note.get_top(), DOWN, buff=0.12).align_to(note, LEFT).shift(RIGHT * 0.3)
        n_txt = Text(
            "CLI: python -m pipeline.cli '<topic>' . <seconds> <quality> <workers> <voiceover>\n"
            "  e.g. 8 low 4 true   →   scenes render in parallel, cached, then muxed to final_vid.mp4",
            font_size=13,
            color=C_MUTED,
            line_spacing=1.4,
        )
        n_txt.move_to(note.get_center() + DOWN * 0.2)
        self.play(FadeIn(note), Write(n_title), FadeIn(n_txt, shift=UP * 0.2), run_time=0.9)
        self.wait(4.0)
        self.play(*[FadeOut(mob) for mob in self.mobjects])


# ===========================================================================
# SCENE 11 — Summary / recap
# ===========================================================================
class SummaryScene(Scene):
    def construct(self):
        set_dark_style(self)
        hdr = header(self, "Recap", "How it all fits together")

        recap = [
            ("1", "Topic in", "User gives a plain-text topic", C_TEXT),
            ("2", "LLM plans", "Text model writes lesson plan + storyboard JSON", C_SECONDARY),
            ("3", "JSON drives", "Engine parses, validates, repairs JSON against catalog.json", C_WARN),
            ("4", "Manim renders", "Vector scenes rendered to MP4 (cached, concurrent)", C_SUCCESS),
            ("5", "Mux + voiceover", "ffmpeg concatenates scenes, adds narration → final_vid.mp4", C_PRIMARY),
        ]

        rows = VGroup()
        for num, name, desc, color in recap:
            badge_circle = Circle(radius=0.28, color=color, fill_color=C_PANEL, fill_opacity=1.0, stroke_width=2)
            nt = Text(num, font_size=16, color=color, weight=BOLD).move_to(badge_circle.get_center())
            badge = VGroup(badge_circle, nt)
            nm = Text(name, font_size=16, color=color, weight=BOLD)
            dc = Text(desc, font_size=13, color=C_TEXT)
            text_col = VGroup(nm, dc).arrange(DOWN, buff=0.08, aligned_edge=LEFT)
            row = VGroup(badge, text_col).arrange(RIGHT, buff=0.35, aligned_edge=UP)
            rows.add(row)
        rows.arrange(DOWN, buff=0.35, aligned_edge=LEFT)
        rows.next_to(hdr, DOWN, buff=0.6).to_edge(LEFT, buff=0.9)

        for row in rows:
            self.play(FadeIn(row, shift=RIGHT * 0.2), run_time=0.25)

        # Final banner
        banner = Rectangle(width=11, height=1.3, fill_color=C_PRIMARY, fill_opacity=0.15,
                           stroke_color=C_PRIMARY, stroke_width=2)
        banner.to_edge(DOWN, buff=0.6)
        b1 = Text("Cheaper than diffusion · 3–8 minute target · JSON-driven · Manim-powered",
                  font_size=17, color=C_PRIMARY, weight=BOLD)
        b2 = Text("Gaurimation  ·  topic → final_vid.mp4", font_size=15, color=C_MUTED)
        bgroup = VGroup(b1, b2).arrange(DOWN, buff=0.15)
        bgroup.move_to(banner.get_center())
        self.play(FadeIn(banner), Write(bgroup), run_time=0.9)
        self.wait(4.5)
        self.play(*[FadeOut(mob) for mob in self.mobjects])


# ===========================================================================
# SCENE 12 — Outro
# ===========================================================================
class OutroScene(Scene):
    def construct(self):
        set_dark_style(self)
        header(self, "Try it yourself", "Run the pipeline end-to-end")

        cmd_card = card(width=10.5, height=2.2, fill_color="#0d1426", stroke_color=C_SUCCESS)
        cmd_card.move_to(UP * 0.4)
        cmd_title = Text("CLI command", font_size=16, color=C_SUCCESS, weight=BOLD)
        cmd_title.next_to(cmd_card.get_top(), DOWN, buff=0.14).align_to(cmd_card, LEFT).shift(RIGHT * 0.3)
        cmd = Text(
            'python -m pipeline.cli "How a synchronous motor works" . 8 low 4 true',
            font_size=16,
            color=C_TEXT,
            font="Consolas",
        )
        cmd.width = 9.8
        cmd.next_to(cmd_title, DOWN, buff=0.28).align_to(cmd_title, LEFT)
        args = Text(
            "topic  out_dir  seconds  quality  workers  voiceover  ->  final_vid.mp4",
            font_size=13,
            color=C_MUTED,
            font="Consolas",
        )
        args.next_to(cmd, DOWN, buff=0.2).align_to(cmd, LEFT)

        self.play(Create(cmd_card), Write(cmd_title), Write(cmd), run_time=0.9)
        self.play(FadeIn(args, shift=UP * 0.2), run_time=0.6)
        self.wait(2.5)

        thanks = Text("Thanks for watching — Gaurimation", font_size=34, color=C_TEXT, weight=BOLD)
        thanks.move_to(DOWN * 1.6)
        self.play(Write(thanks), run_time=1.0)
        self.wait(3.0)


# ---------------------------------------------------------------------------
# Render order (used by __main__)
# ---------------------------------------------------------------------------
SCENE_ORDER = [
    "TitleScene",
    "WhatItDoesScene",
    "RepoLayoutScene",
    "PipelineFlowScene",
    "StageDetailsScene",
    "JsonStoryboardScene",
    "EngineReadsJsonScene",
    "TextModelToVideoScene",
    "CostComparisonScene",
    "TargetLengthScene",
    "SummaryScene",
    "OutroScene",
]


__all__ = SCENE_ORDER + ["SCENE_ORDER"]


if __name__ == "__main__":
    """
    Render the full explainer when run as:
        python explain.py

    This renders each scene in SCENE_ORDER with Manim (low quality by default
    for speed) and then concatenates them into media/videos/explain/explainer.mp4.

    You can also render a single scene manually:
        manim -pql explain.py TitleScene
    """
    import subprocess
    import sys
    import shutil
    from pathlib import Path

    here = Path(__file__).resolve().parent
    quality = sys.argv[1] if len(sys.argv) > 1 else "-ql"  # -ql / -qm / -qh
    media_dir = here / "media"
    videos_dir = media_dir / "videos" / "explain"

    # Map quality flag to Manim's output folder name
    quality_dir = {"-ql": "480p15", "-qm": "720p30", "-qh": "1080p60"}.get(quality, "480p15")

    rendered = []
    for scene_name in SCENE_ORDER:
        cmd = [sys.executable, "-m", "manim", quality, str(here / "explain.py"), scene_name]
        print(f"\n==> Rendering {scene_name}")
        result = subprocess.run(cmd, cwd=str(here))
        if result.returncode != 0:
            raise SystemExit(f"Failed rendering {scene_name} (exit {result.returncode})")
        video_path = videos_dir / quality_dir / f"{scene_name}.mp4"
        if not video_path.exists():
            raise SystemExit(f"Expected output not found: {video_path}")
        rendered.append(video_path)

    # Concatenate with ffmpeg
    out_path = videos_dir / "explainer.mp4"
    list_file = videos_dir / "concat_list.txt"
    with open(list_file, "w", encoding="utf-8") as f:
        for p in rendered:
            # ffmpeg concat needs forward slashes / escaped paths
            f.write(f"file '{p.as_posix()}'\n")

    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        # Try imageio-ffmpeg if system ffmpeg isn't on PATH
        try:
            import imageio_ffmpeg
            ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
        except Exception:
            ffmpeg = None

    if ffmpeg:
        concat_cmd = [
            ffmpeg, "-y", "-f", "concat", "-safe", "0",
            "-i", str(list_file),
            "-c", "copy",
            str(out_path),
        ]
        print(f"\n==> Concatenating {len(rendered)} scenes -> {out_path}")
        subprocess.run(concat_cmd, check=True)
        print(f"\nDone. Final video: {out_path}")
    else:
        print("\nRendered all scenes, but ffmpeg was not found for concatenation.")
        print("Scene files:")
        for p in rendered:
            print(" -", p)
