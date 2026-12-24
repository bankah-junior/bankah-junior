"""Builds the README graphics. Edit the text below, then: python assets/build.py

Needs fonttools, and Bahnschrift (ships with Windows). Text becomes outlines, so
it looks the same for every visitor.
"""
from functools import lru_cache
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

OUT = Path(__file__).parent
THEMES = {
    "dark": dict(ink="#f0f3f6", muted="#9aa4af", rule="#2b323b", gold="#f0b43c"),
    "light": dict(ink="#16191d", muted="#59636e", rule="#d5dae0", gold="#a86f00"),
}

# Icons sit in a 44x44 box. {gold} marks the one part that matters.
PROJECTS = [
    ("myspace", "MySpace", "A calmer Windows desktop for focused work",
     '<path d="M8 4h20M4 8v20M8 32h4M32 8v4" stroke-dasharray="3 4"/>'
     '<rect x="16" y="16" width="24" height="24" rx="3" stroke="{gold}"/>'),
    ("trade-helper", "Trade Helper", "Locks MetaTrader 5 so you stick to your plan",
     '<path d="M13 20v-6a9 9 0 0 1 18 0v6"/><rect x="6" y="20" width="32" height="20" rx="3"/>'
     '<path d="M22 27v6" stroke="{gold}"/>'),
    ("thetraderdesk", "TheTraderDesk", "A trading journal for web and desktop",
     '<path d="M9 4h26v36H9zM16 4v36"/><path d="M22 27l4-5 3 3 6-9" stroke="{gold}"/>'),
    ("mql5-tests", "MQL5 Test Framework", "Unit testing for Expert Advisors",
     '<path d="M15 8L4 22l11 14M29 8l11 14-11 14"/><path d="M16 22l4 5 8-10" stroke="{gold}"/>'),
]
LINKS = ["Portfolio", "LinkedIn", "X", "YouTube"]


@lru_cache
def font(weight, width):
    f = TTFont("C:/Windows/Fonts/bahnschrift.ttf")
    return instantiateVariableFont(f, {"wght": weight, "wdth": width})


def text(s, x, y, size, fill, weight=400, width=100, track=0.0):
    """Return (svg path, end x)."""
    f = font(weight, width)
    glyphs, cmap, k = f.getGlyphSet(), f.getBestCmap(), size / f["head"].unitsPerEm
    pen = SVGPathPen(glyphs, ntos=lambda v: f"{v:.1f}".rstrip("0").rstrip("."))
    for ch in s:
        g = glyphs[cmap[ord(ch)]]
        g.draw(TransformPen(pen, (k, 0, 0, -k, x, y)))
        x += g.width * k + track
    return f'<path fill="{fill}" d="{pen.getCommands()}"/>', x


def save(name, theme, w, h, body, title):
    (OUT / f"{name}-{theme}.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}" role="img"><title>{title}</title>{body}</svg>\n',
        encoding="utf-8", newline="\n")


def header(t, c):
    # A quiet line that becomes an uptrend and breaks its last high (dashed).
    line = "M0 236H520L574 196L608 216L668 152L706 184L812 112"
    body = (
        text("Anthony Bekoe Bankah", 0, 66, 76, c["ink"], 700, 88, -0.8)[0]
        + text("Software engineer and fund manager.", 0, 122, 27, c["ink"])[0]
        + text("I build full-stack apps and trading tools.", 0, 158, 27, c["muted"])[0]
        + text("TypeScript, Python, Java, MQL5, AWS", 0, 194, 27, c["muted"])[0]
        + f'<path d="M668 152H752" stroke="{c["muted"]}" stroke-width="1.5" stroke-dasharray="4 5"/>'
        f'<path d="{line}" fill="none" stroke="{c["gold"]}" '
        'stroke-width="3" stroke-linejoin="round"/>'
        f'<circle cx="812" cy="112" r="7" fill="{c["gold"]}"/>')
    save("header", t, 840, 252, body, "Anthony Bekoe Bankah")


def project(t, c, slug, name, desc, icon):
    body = (
        f'<g transform="translate(2 28)" fill="none" stroke="{c["muted"]}" stroke-width="2.5" '
        f'stroke-linecap="round" stroke-linejoin="round">{icon.format(**c)}</g>'
        + text(name, 74, 48, 33, c["ink"], 600, 94)[0]
        + text(desc, 74, 82, 24, c["muted"])[0]
        + f'<path d="M808 60l18-18M812 42h14v14" fill="none" stroke="{c["muted"]}" stroke-width="2.5"/>'
        f'<path d="M0 107.5H840" stroke="{c["rule"]}"/>')
    save(slug, t, 840, 108, body, name)


def link(t, c, name):
    path, end = text(name, 0, 27, 17, c["ink"], 500)
    w = round(end) + 16
    body = path + f'<path d="M0 35.5H{end:.0f}" stroke="{c["gold"]}" stroke-width="2"/>'
    save(name.lower(), t, w, 44, body, name)


for theme, colors in THEMES.items():
    header(theme, colors)
    for p in PROJECTS:
        project(theme, colors, *p)
    for n in LINKS:
        link(theme, colors, n)
