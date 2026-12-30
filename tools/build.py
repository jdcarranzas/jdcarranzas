"""Draws the images of the profile README.

pip install fonttools brotli uharfbuzz
python tools/build.py <folder that holds @fontsource-variable>

Text becomes outlines, because GitHub does not load web fonts inside an SVG.
Figures and copy are the ones in jdcarranzas.github.io/content/projects.
"""
import io
import math
import random
import sys
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

FONTS = Path(sys.argv[1] if len(sys.argv) > 1 else "../portfolio-ui/node_modules/@fontsource-variable")
OUT = Path(__file__).resolve().parent.parent / "assets"
BLUE = "#2f2bff"

THEMES = {
    "dark": dict(ink="#ece9e3", muted="#a3a69c", block="#232322", on_block="#ece9e3", dot="#4a4a47",
                 panel="#ece9e3", p_ink="#1a1a1a", p_muted="#55594f", arrow=BLUE),
    "light": dict(ink="#1a1a1a", muted="#55594f", block="#ece9e3", on_block="#1a1a1a", dot="#c4c0b6",
                  panel="#232322", p_ink="#ece9e3", p_muted="#b4b6ad", arrow="#ece9e3"),
}

CARDS = [
    ("siembra-futuro", "Siembra Futuro", "36/36", "broken rules caught", True,
     "A per-child timeline for parents in Colombia. Deterministic core; the AI only explains, with literal citations."),
    ("incidentops", "IncidentOps", "6/6", "injection cases held", False,
     "LangGraph agents, MCP server and RAG over a rule-engine fallback, with a security floor no injected prompt can talk down."),
    ("ai-news-agent", "AI News Agent", "0.968", "filter F1", False,
     "Three chained agents pick a handful of stories out of a sea of news, scored against a golden set."),
    ("keycloak-e2e", "Keycloak, end to end", "0/180", "failed logins, one replica down", True,
     "I deployed it, observed it, then tried to break it."),
    ("journey-analytics", "Journey Analytics", "4.5%", "synthetic registration rate, 95% interval 4.1–5.0%", True,
     "One engine, one JSON config per journey: friction, Markov paths and page credit, validated on synthetic data with planted effects."),
    ("bayesian-cointegrated-panels", "Bayesian cointegrated panels", "98%", "long-run coverage, 100+ weeks", False,
     "Hierarchical prior over Koop et al. (2008), own Gibbs sampler, simulation before real data."),
]


class Face:
    def __init__(self, file, **axes):
        font = TTFont(FONTS / file)
        have = {a.axisTag: a for a in font["fvar"].axes}
        font = instantiateVariableFont(font, {t: axes.get(t, a.defaultValue) for t, a in have.items()})
        font.flavor = None
        raw = io.BytesIO()
        font.save(raw)
        self.glyphs, self.order = font.getGlyphSet(), font.getGlyphOrder()
        self.upm = font["head"].unitsPerEm
        self.hb = hb.Font(hb.Face(raw.getvalue()))

    def shape(self, text):
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(self.hb, buf)
        return list(zip(buf.glyph_infos, buf.glyph_positions))

    def width(self, text, size, track=0.0):
        return sum(p.x_advance * size / self.upm + track * size for _, p in self.shape(text))

    def path(self, text, x, y, size, fill, track=0.0):
        k, pen = size / self.upm, SVGPathPen(self.glyphs, ntos=lambda v: f"{v:.1f}".rstrip("0").rstrip("."))
        for info, pos in self.shape(text):
            name = self.order[info.codepoint]
            self.glyphs[name].draw(TransformPen(pen, (k, 0, 0, -k, x + pos.x_offset * k, y)))
            x += pos.x_advance * k + track * size
        return f'<path fill="{fill}" d="{pen.getCommands()}"/>', x

    def wrap(self, text, size, width):
        lines, line = [], ""
        for word in text.split():
            trial = f"{line} {word}".strip()
            if self.width(trial, size) > width and line:
                lines.append(line)
                line = word
            else:
                line = trial
        return [*lines, line]


SERIF = Face("newsreader/files/newsreader-latin-standard-normal.woff2", opsz=48, wght=400)
SANS = Face("inter/files/inter-latin-wght-normal.woff2", wght=400)
MEDIUM = Face("inter/files/inter-latin-wght-normal.woff2", wght=500)


def svg(w, h, body, title, style=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img">'
            f"<title>{title}</title>{style}{body}</svg>\n")


def lines(face, rows, x, y, size, lead, fill):
    return "".join(face.path(r, x, y + i * lead, size, fill)[0] for i, r in enumerate(rows))


def panel(x, y, w, h, r, fill):
    """One round corner only, like the J of the logo."""
    return f'<path fill="{fill}" d="M{x} {y + h}V{y + r}A{r} {r} 0 0 1 {x + r} {y}H{x + w}V{y + h}Z"/>'


def big_c(cx, cy, r, stroke):
    a = math.radians(45)
    dx, dy = r * math.cos(a), r * math.sin(a)
    return (f'<path fill="none" stroke="{BLUE}" stroke-width="{stroke}" '
            f'd="M{cx + dx:.1f} {cy - dy:.1f}A{r} {r} 0 1 0 {cx + dx:.1f} {cy + dy:.1f}"/>')


def in_logo(x, y):
    """Which part of the logo (viewBox 100 x 50) a point falls on."""
    if 88 <= x <= 100 and 38 <= y <= 50:
        return "dot"
    if 24 <= x <= 38 and 0 <= y <= 30:
        return "ink"
    if y >= 30 and 5 <= math.hypot(x - 19, y - 30) <= 19:
        return "ink"
    d = math.hypot(x - 67, y - 25)
    if 11 <= d <= 25 and abs(math.atan2(y - 25, x - 67)) > math.radians(42):
        return "ink"
    return None


GROUPS = 10


def dot_logo(x, y, width, ink, count):
    rng, k = random.Random(5), width / 100
    paths = {}
    placed = 0
    while placed < count:
        px, py = rng.uniform(0, 100), rng.uniform(0, 50)
        part = in_logo(px, py)
        if not part:
            continue
        spread = 2.6 if rng.random() < 0.05 else 0.25
        px, py = px + rng.gauss(0, spread), py + rng.gauss(0, spread)
        paths.setdefault((part, rng.randrange(GROUPS)), []).append(f"M{x + px * k:.1f} {y + py * k:.1f}h0")
        placed += 1
    return "".join(
        f'<path class="g g{g}" d="{"".join(d)}" fill="none" stroke-linecap="round" stroke-width="1.3" '
        f'stroke="{BLUE if part == "dot" and ink != "#ece9e3" else ("#8b88ff" if part == "dot" else ink)}"/>'
        for (part, g), d in sorted(paths.items()))


def gather():
    """The dots gather once, on load. Without animation they are already in place."""
    rng, rules = random.Random(9), ""
    for g in range(GROUPS):
        a = rng.uniform(0, 2 * math.pi)
        rules += (f"@keyframes k{g}{{from{{opacity:0;transform:translate({60 * math.cos(a):.0f}px,"
                  f"{34 * math.sin(a):.0f}px)}}}}.g{g}{{animation:k{g} 1.6s {g * 0.07:.2f}s cubic-bezier(.2,.8,.2,1) both}}")
    return f"<style>@media (prefers-reduced-motion:no-preference){{{rules}}}</style>"


TITLE = [("Built with ", "care", ","), ("measured with ", "patience", ","), ("tested till it ", "breaks", ".")]
INTRO = ("I build ML and AI systems end to end, and measure them before trusting them: Bayesian models, agent "
         "pipelines, platforms that survive a GameDay or a demo.")
WHO = "Juan David Carranza-Sánchez"


def headline(x, y, size, lead, t):
    out = ""
    for i, (a, b, c) in enumerate(TITLE):
        cx = x
        for text, fill in ((a, t["ink"]), (b, BLUE), (c, t["ink"])):
            p, cx = SERIF.path(text, cx, y + i * lead, size, fill, -0.015)
            out += p
    return out


def signature(x, y, t):
    return (MEDIUM.path(WHO, x, y, 14, t["p_ink"])[0]
            + lines(SANS, ["Senior Data Scientist at Blend360", "Bogotá, Colombia"], x, y + 21, 13.5, 21, t["p_muted"]))


def hero(t):
    body = big_c(690, 152, 109, 82) + f'<rect x="803" y="194" width="57" height="70" fill="{BLUE}"/>'
    body += f'<circle cx="612" cy="212" r="98" fill="none" stroke="{BLUE}" stroke-width="1.2"/>'
    body += panel(586, 246, 274, 214, 42, t["panel"])
    body += dot_logo(638, 274, 170, t["p_ink"], 1500) + signature(612, 392, t)
    body += headline(0, 116, 52, 54, t)
    body += lines(SANS, SANS.wrap(INTRO, 17, 490), 0, 300, 17, 28, t["muted"])
    return svg(860, 460, body, "Built with care, measured with patience, tested till it breaks.", gather())


def hero_phone(t):
    body = big_c(262, 118, 82, 61) + f'<rect x="346" y="150" width="34" height="50" fill="{BLUE}"/>'
    body += panel(118, 182, 262, 192, 38, t["panel"])
    body += dot_logo(164, 204, 160, t["p_ink"], 1300) + signature(142, 314, t)
    body += headline(0, 432, 38, 40, t)
    body += lines(SANS, SANS.wrap(INTRO, 16, 372), 0, 552, 16, 25, t["muted"])
    return svg(380, 640, body, "Built with care, measured with patience, tested till it breaks.", gather())


def card(c, t):
    _, name, figure, label, blue, text = c
    fill, on, dot = (BLUE, "#ffffff", "#7b78ff") if blue else (t["block"], t["on_block"], t["dot"])
    body = (f'<defs><pattern id="d" width="14" height="14" patternUnits="userSpaceOnUse">'
            f'<circle cx="7" cy="7" r="1" fill="{dot}"/></pattern></defs>'
            f'<rect width="350" height="190" fill="{fill}"/><rect y="98" width="350" height="92" fill="url(#d)"/>')
    p, end = SERIF.path(figure, 18, 62, 58, on, -0.02)
    body += p
    rows = MEDIUM.wrap(label, 13.5, 350 - end - 26)
    body += lines(MEDIUM, rows, end + 14, 62 - (len(rows) - 1) * 18, 13.5, 18, on)
    body += panel(46, 86, 364, 138, 34, t["panel"])
    body += SERIF.path(name, 76, 124, 25, t["p_ink"], -0.01)[0]
    body += lines(SANS, SANS.wrap(text, 13.5, 306), 76, 148, 13.5, 20, t["p_muted"])
    body += f'<path d="M362 204h24m-7-7 7 7-7 7" fill="none" stroke="{t["arrow"]}" stroke-width="1.5"/>'
    return svg(430, 244, f'<g transform="translate(10 5)">{body}</g>', f"{name}: {figure} {label}. {text}")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for theme, t in THEMES.items():
        (OUT / f"hero-{theme}.svg").write_text(hero(t), encoding="utf-8")
        (OUT / f"hero-phone-{theme}.svg").write_text(hero_phone(t), encoding="utf-8")
        for c in CARDS:
            (OUT / f"{c[0]}-{theme}.svg").write_text(card(c, t), encoding="utf-8")
