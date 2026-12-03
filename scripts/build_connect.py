"""Build the Connect With Me order buttons and the trade-confirmation footer.

    python scripts/build_connect.py

The images hold no URLs or handles: links live in README.md, so changing a
username is a README edit. Re-run only to add a platform or change wording.
Output: assets/connect/<key>-{dark,light}.svg and assets/connect/footer-{dark,light}.svg
"""
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "assets" / "connect"
SANS = "'Segoe UI', Ubuntu, Helvetica, Arial, sans-serif"
MONO = "Consolas, 'Fira Code', 'Courier New', monospace"

THEMES = {
    "dark": dict(bg="#0D1117", panel="#161B22", border="#30363D", text="#E6EDF3", muted="#8B949E",
                 up="#3FB950", warn="#D29922", down="#F85149", ink="#E6EDF3"),
    "light": dict(bg="#FFFFFF", panel="#F6F8FA", border="#D0D7DE", text="#1F2328", muted="#59636E",
                  up="#1A7F37", warn="#9A6700", down="#CF222E", ink="#1F2328"),
}


# ── logo glyphs, drawn inside a 48x48 tile at (12, 12) ─────────────────
def g_portfolio():
    return ('<circle cx="36" cy="36" r="13" fill="none" stroke="#fff" stroke-width="2.2"/>'
            '<ellipse cx="36" cy="36" rx="5.5" ry="13" fill="none" stroke="#fff" stroke-width="2"/>'
            '<line x1="23" y1="36" x2="49" y2="36" stroke="#fff" stroke-width="2"/>'
            '<path d="M25.5 29 H46.5 M25.5 43 H46.5" stroke="#fff" stroke-width="1.6"/>')


def g_linkedin():
    return f'<text x="36" y="45.5" text-anchor="middle" style="font:800 26px {SANS};fill:#fff">in</text>'


def g_x():
    return ('<path d="M25 24 H31.5 L47 48 H40.5 Z" fill="#fff"/>'
            '<path d="M46 24 L38 33.2 M34 37.8 L26 48" stroke="#fff" stroke-width="2.4" stroke-linecap="round"/>')


def g_dev():
    return f'<text x="36" y="40.5" text-anchor="middle" style="font:900 14px {SANS};fill:#fff;letter-spacing:.02em">DEV</text>'


def g_instagram():
    return ('<rect x="24" y="24" width="24" height="24" rx="7" fill="none" stroke="#fff" stroke-width="2.4"/>'
            '<circle cx="36" cy="36" r="5.6" fill="none" stroke="#fff" stroke-width="2.4"/>'
            '<circle cx="43" cy="29" r="1.7" fill="#fff"/>')


def g_youtube():
    return ('<rect x="22" y="27" width="28" height="19" rx="6" fill="#fff"/>'
            '<path d="M33 31.5 L40.5 36.5 L33 41.5 Z" fill="#FF0000"/>')


# key, label, action, tile fill, glyph, action colour (None = theme ink)
BUTTONS = [
    ("portfolio", "Portfolio", "VIEW", "#14B8A6", g_portfolio, "#14B8A6"),
    ("linkedin", "LinkedIn", "CONNECT", "#0A66C2", g_linkedin, "#3B8FE3"),
    ("x", "X / Twitter", "FOLLOW", "#000000", g_x, None),
    ("dev", "DEV Community", "READ", "#0A0A0A", g_dev, None),
    ("instagram", "Instagram", "FOLLOW", "url(#ig)", g_instagram, "#DD2A7B"),
    ("youtube", "YouTube", "WATCH", "#FF0000", g_youtube, "#FF3B3B"),
]


def button(i, key, label, action, tile, glyph, acol, t):
    W, H = 280, 72
    acol = acol or t["ink"]
    tile_stroke = f' stroke="{t["border"]}"' if tile in ("#000000", "#0A0A0A") else ""
    delay = i * 0.7
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{label}: {action.lower()}">
<title>{label} — {action.title()}</title>
<defs>
  <linearGradient id="ig" x1="0" y1="1" x2="1" y2="0"><stop offset="0" stop-color="#F58529"/><stop offset=".45" stop-color="#DD2A7B"/><stop offset=".75" stop-color="#8134AF"/><stop offset="1" stop-color="#515BD4"/></linearGradient>
  <linearGradient id="sh" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".16"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
  <clipPath id="bc"><rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="12"/></clipPath>
</defs>
<style>
  .sh {{ transform: translateX(-120px); animation: sh 4.2s ease-in-out {delay:.2f}s infinite; }}
  .dot {{ animation: dot 1.6s ease-in-out {delay:.2f}s infinite; }}
  .in {{ opacity: 0; animation: in .5s ease-out {0.1 + i * 0.12:.2f}s forwards; }}
  @keyframes sh {{ 0% {{ transform: translateX(-120px); }} 35%, 100% {{ transform: translateX({W + 40}px); }} }}
  @keyframes dot {{ 50% {{ opacity: .3; }} }}
  @keyframes in {{ from {{ opacity: 0; transform: translateY(4px); }} to {{ opacity: 1; transform: none; }} }}
  @media (prefers-reduced-motion: reduce) {{ .sh, .dot {{ animation: none; }} .sh {{ opacity: 0; }} .in {{ animation: none; opacity: 1; }} }}
</style>
<g class="in">
<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="12" fill="{t["panel"]}" stroke="{t["border"]}"/>
<rect x="1" y="1" width="4" height="{H - 2}" fill="{acol}" clip-path="url(#bc)"/>
<rect x="12" y="12" width="48" height="48" rx="11" fill="{tile}"{tile_stroke}/>
{glyph()}
<text x="74" y="32" style="font:700 15.5px {SANS};fill:{t["text"]}">{label}</text>
<text x="74" y="53" style="font:700 12px {MONO};fill:{acol};letter-spacing:.08em">▸ {action}</text>
<rect x="{W - 60}" y="26" width="46" height="20" rx="10" fill="none" stroke="{t["up"]}" stroke-opacity=".55"/>
<circle class="dot" cx="{W - 49}" cy="36" r="3.5" fill="{t["up"]}"/>
<text x="{W - 41}" y="40" style="font:700 9.5px {MONO};fill:{t["up"]}">OPEN</text>
<g clip-path="url(#bc)"><rect class="sh" x="0" y="0" width="90" height="{H}" fill="url(#sh)"/></g>
</g>
</svg>
'''


def footer(t):
    W, H = 900, 150
    cmd = '<tspan fill="{0}">&gt;</tspan> connect --with anthony --market <tspan fill="{1}">"tech × finance"</tspan>'
    cmd = cmd.format(t["up"], t["warn"])
    candles = [(0, 10, -2, 7), (7, 12, 4, 5), (5, 14, 3, 12), (12, 15, 9, 10), (10, 19, 9, 17), (17, 22, 14, 21), (21, 23, 16, 18), (18, 28, 17, 26)]
    cs = []
    for i, (o, h, l, c) in enumerate(candles):
        x = 700 + i * 20
        col = t["up"] if c >= o else t["down"]

        def py(v):
            return 96 - v * 2.2
        top, bot = py(max(o, c)), py(min(o, c))
        cs.append(f'<g class="cd" style="animation-delay:{2.9 + i * 0.09:.2f}s">'
                  f'<line x1="{x}" y1="{py(h):.1f}" x2="{x}" y2="{py(l):.1f}" stroke="{col}" stroke-width="1.6"/>'
                  f'<rect x="{x - 5}" y="{top:.1f}" width="10" height="{max(bot - top, 1.5):.1f}" rx="1" fill="{col}"/></g>')
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Order filled: let's build something where tech meets finance">
<title>Order filled — let's build something where tech meets finance</title>
<defs><clipPath id="type"><rect class="ty" x="30" y="22" width="560" height="26"/></clipPath></defs>
<style>
  .ty {{ transform-box: fill-box; transform-origin: left center; transform: scaleX(0); animation: ty 1.6s steps(48) .3s forwards; }}
  .cur {{ animation: blink 1s steps(1) infinite; }}
  .pend {{ animation: out .3s ease-in 2.3s forwards; }}
  .fill {{ opacity: 0; animation: in .4s ease-out 2.4s forwards; }}
  .msg {{ opacity: 0; animation: in .6s ease-out 2.7s forwards; }}
  .cd {{ opacity: 0; animation: grow .35s ease-out forwards; transform-box: fill-box; transform-origin: center bottom; }}
  .sig {{ opacity: 0; animation: in .8s ease-out 3.8s forwards; }}
  .stamp {{ opacity: 0; transform-box: fill-box; transform-origin: center; animation: stamp .45s cubic-bezier(.3,1.6,.6,1) 2.4s forwards; }}
  @keyframes ty {{ to {{ transform: scaleX(1); }} }}
  @keyframes blink {{ 50% {{ opacity: 0; }} }}
  @keyframes out {{ to {{ opacity: 0; }} }}
  @keyframes in {{ from {{ opacity: 0; transform: translateY(4px); }} to {{ opacity: 1; transform: none; }} }}
  @keyframes grow {{ from {{ opacity: 0; transform: scaleY(.1); }} to {{ opacity: 1; transform: scaleY(1); }} }}
  @keyframes stamp {{ from {{ opacity: 0; transform: scale(1.8) rotate(-12deg); }} to {{ opacity: 1; transform: scale(1) rotate(-8deg); }} }}
  @media (prefers-reduced-motion: reduce) {{
    .ty, .cur, .pend, .fill, .msg, .cd, .sig, .stamp {{ animation: none; }}
    .ty {{ transform: none; }} .pend {{ opacity: 0; }} .fill, .msg, .cd, .sig {{ opacity: 1; }}
    .stamp {{ opacity: 1; transform: rotate(-8deg); }}
  }}
</style>
<rect x="1" y="1" width="{W - 2}" height="{H - 2}" rx="12" fill="{t["bg"]}" stroke="{t["border"]}" stroke-dasharray="6 5"/>
<g clip-path="url(#type)"><text x="30" y="41" style="font:600 15px {MONO};fill:{t["text"]}">{cmd}</text></g>
<rect class="cur" x="30" y="52" width="9" height="2.5" fill="{t["up"]}"/>
<text x="30" y="78" style="font:600 12px {MONO};fill:{t["muted"]}">ORDER #BNK-0001 · SIDE: COLLAB · STATUS:</text>
<g class="pend"><text x="334" y="78" style="font:800 12px {MONO};fill:{t["warn"]}">PENDING…</text></g>
<g class="fill"><text x="334" y="78" style="font:800 12px {MONO};fill:{t["up"]}">✓ FILLED</text></g>
<g class="msg"><text x="30" y="112" style="font:700 19px {SANS};fill:{t["text"]}">Let’s build something where tech meets finance.</text>
<text x="30" y="132" style="font:400 12.5px {SANS};fill:{t["muted"]}">Open to collaborations, freelance work and good conversations about code &amp; markets.</text></g>
<g class="stamp"><rect x="560" y="58" width="104" height="34" rx="6" fill="none" stroke="{t["up"]}" stroke-width="2.5"/>
<text x="612" y="81" text-anchor="middle" style="font:900 15px {MONO};fill:{t["up"]};letter-spacing:.12em">FILLED</text></g>
{"".join(cs)}
<g class="sig"><text x="770" y="128" text-anchor="middle" style="font:italic 600 14px {SANS};fill:{t["text"]}">— Anthony Bekoe Bankah</text></g>
</svg>
'''


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name, t in THEMES.items():
        for i, b in enumerate(BUTTONS):
            (OUT / f"{b[0]}-{name}.svg").write_text(button(i, *b, t), encoding="utf-8")
        (OUT / f"footer-{name}.svg").write_text(footer(t), encoding="utf-8")
    print(f"built {len(BUTTONS) * 2 + 2} images in {OUT}")


if __name__ == "__main__":
    main()
