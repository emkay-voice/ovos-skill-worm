# Copyright 2026 emkay-voice
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""The picture of the game as it is: the garden, the worm, the apple and the
score. One plain SVG - no scripts, no animation, no filters - so it shows on
every screen. A new one is drawn every tick; the skill sends it to the screen."""
import base64

W, H = 800, 500                  # lying
PW, PH = 480, 960                # standing
FONT = 'font-family="DejaVu Sans, Verdana, sans-serif"'
DEFS = ('<defs>'
        '<radialGradient id="bg" cx="0.5" cy="0.4" r="0.9"><stop offset="0" stop-color="#1d4a2a"/>'
        '<stop offset="1" stop-color="#0b1f12"/></radialGradient>'
        '<linearGradient id="title" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#b6f36b"/>'
        '<stop offset="1" stop-color="#ffd23f"/></linearGradient>'
        '<radialGradient id="apple" cx="0.35" cy="0.35" r="0.75"><stop offset="0" stop-color="#ff8a80"/>'
        '<stop offset="0.6" stop-color="#e53935"/><stop offset="1" stop-color="#a31515"/></radialGradient>'
        '<radialGradient id="gold" cx="0.35" cy="0.35" r="0.75"><stop offset="0" stop-color="#fff6b8"/>'
        '<stop offset="0.55" stop-color="#ffd23f"/><stop offset="1" stop-color="#e09b00"/></radialGradient>'
        '<linearGradient id="panel" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1f4d2c"/>'
        '<stop offset="1" stop-color="#0f2a18"/></linearGradient>'
        '</defs>')
EYES = {"right": (0.18, -0.2, 0.18, 0.2), "left": (-0.18, -0.2, -0.18, 0.2),
        "up": (-0.2, -0.18, 0.2, -0.18), "down": (-0.2, 0.18, 0.2, 0.18)}


def _garden(g, x0, y0, cell):
    out = [f'<rect x="{x0 - 6}" y="{y0 - 6}" width="{g["w"] * cell + 12}" height="{g["h"] * cell + 12}" rx="14" '
           f'fill="#5d3a1a"/>']
    for y in range(g["h"]):
        for x in range(g["w"]):
            shade = "#3f8f3a" if (x + y) % 2 else "#4a9c43"
            out.append(f'<rect x="{x0 + x * cell:.1f}" y="{y0 + y * cell:.1f}" width="{cell:.1f}" height="{cell:.1f}" fill="{shade}"/>')
    return out


def _apple(cx, cy, r, fill):
    return (f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r * 1.35:.1f}" fill="#ffffff" fill-opacity="0.12"/>'
            f'<circle cx="{cx:.1f}" cy="{cy + r * 0.08:.1f}" r="{r:.1f}" fill="url(#{fill})"/>'
            f'<path d="M{cx:.1f} {cy - r * 0.75:.1f} q{r * 0.1:.1f} {-r * 0.45:.1f} {r * 0.35:.1f} {-r * 0.55:.1f}" '
            f'stroke="#5d3a1a" stroke-width="{r * 0.16:.1f}" fill="none" stroke-linecap="round"/>'
            f'<ellipse cx="{cx + r * 0.42:.1f}" cy="{cy - r * 0.92:.1f}" rx="{r * 0.32:.1f}" ry="{r * 0.16:.1f}" '
            f'fill="#7ed957" transform="rotate(-25 {cx + r * 0.42:.1f} {cy - r * 0.92:.1f})"/>')


def _worm(g, x0, y0, cell):
    pts = [(x0 + x * cell + cell / 2, y0 + y * cell + cell / 2) for x, y in g["worm"]]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in reversed(pts))
    out = [f'<polyline points="{line}" fill="none" stroke="#1b5e20" stroke-width="{cell * 0.86:.1f}" '
           f'stroke-linecap="round" stroke-linejoin="round"/>',
           f'<polyline points="{line}" fill="none" stroke="#f48fb1" stroke-width="{cell * 0.7:.1f}" '
           f'stroke-linecap="round" stroke-linejoin="round"/>']
    for i, (x, y) in enumerate(pts[1:], 1):                    # the rings of a worm
        if i % 2 == 0:
            out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{cell * 0.22:.1f}" fill="#f06292" fill-opacity="0.8"/>')
    hx, hy = pts[0]
    out.append(f'<circle cx="{hx:.1f}" cy="{hy:.1f}" r="{cell * 0.48:.1f}" fill="#f48fb1" stroke="#1b5e20" stroke-width="{cell * 0.08:.1f}"/>')
    ax, ay, bx, by = EYES[g["dir"]]
    for ex, ey in ((ax, ay), (bx, by)):
        out.append(f'<circle cx="{hx + ex * cell:.1f}" cy="{hy + ey * cell:.1f}" r="{cell * 0.13:.1f}" fill="#ffffff"/>'
                   f'<circle cx="{hx + ex * cell * 1.25:.1f}" cy="{hy + ey * cell * 1.1:.1f}" r="{cell * 0.07:.1f}" fill="#1a1a2e"/>')
    return out


def _hearts(lives, x, y, size=22, gap=30):
    out = []
    for i in range(3):
        fill = "#ff5f7a" if i < lives else "#ffffff"
        opacity = "1" if i < lives else "0.2"
        cx = x + i * gap
        out.append(f'<path transform="translate({cx} {y}) scale({size / 24:.3f})" fill="{fill}" fill-opacity="{opacity}" '
                   'd="M0 -6 C-3 -12 -12 -11 -12 -4 C-12 3 -4 7 0 12 C4 7 12 3 12 -4 C12 -11 3 -12 0 -6 Z"/>')
    return out


def _stat(x, y, label, value, size=28, label_size=13):
    return (f'<text x="{x}" y="{y}" {FONT} font-size="{label_size}" fill="#b6f36b" letter-spacing="2">{label}</text>'
            f'<text x="{x}" y="{y + size + 2}" {FONT} font-size="{size}" font-weight="bold" fill="#ffffff">{value}</text>')


def _overlay(text, x, y, w, h, size=46):
    if not text:
        return ""
    return (f'<rect x="{x + w * 0.12:.1f}" y="{y + h / 2 - size:.1f}" width="{w * 0.76:.1f}" height="{size * 2}" rx="22" '
            f'fill="#0b1f12" fill-opacity="0.85" stroke="#b6f36b" stroke-width="2"/>'
            f'<text x="{x + w / 2:.1f}" y="{y + h / 2 + size / 3:.1f}" {FONT} font-size="{size}" font-weight="bold" '
            f'fill="#ffffff" text-anchor="middle">{text}</text>')


def compose(g, words, title="THE WORM", overlay="", best=0, portrait=False):
    """The SVG of the game as it is now: 800 x 500 lying, 480 x 960 standing."""
    say = words["say"]
    stats = [(say["hud_points"], str(g["points"])), (say["hud_apples"], str(g["apples"])), (say["hud_best"], str(max(best, g["points"])))]
    if portrait:
        cell = min((PW - 40) / g["w"], 700 / g["h"])
        x0, y0 = (PW - g["w"] * cell) / 2, 224
        out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {PW} {PH}" width="{PW}" height="{PH}">', DEFS,
               f'<rect width="{PW}" height="{PH}" fill="url(#bg)"/>',
               f'<rect x="14" y="14" width="{PW - 28}" height="190" rx="26" fill="url(#panel)" stroke="#b6f36b" stroke-opacity="0.5" stroke-width="2"/>',
               f'<text x="{PW / 2}" y="62" {FONT} font-size="38" font-weight="bold" fill="url(#title)" '
               f'text-anchor="middle" letter-spacing="4">{title.upper()}</text>']
        for i, (label, value) in enumerate(stats):
            out.append(_stat(38 + i * 146, 100, label, value, size=30, label_size=14))
        out += _hearts(g["lives"], PW / 2 - 30, 176, size=24, gap=30)
    else:
        cell = min(520 / g["w"], 440 / g["h"])
        x0, y0 = 30, (H - g["h"] * cell) / 2
        hx = x0 + g["w"] * cell + 26
        hw = W - hx - 20
        out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">', DEFS,
               f'<rect width="{W}" height="{H}" fill="url(#bg)"/>',
               f'<rect x="{hx}" y="{y0 - 6}" width="{hw}" height="{g["h"] * cell + 12}" rx="22" fill="url(#panel)" '
               f'stroke="#b6f36b" stroke-opacity="0.5" stroke-width="2"/>',
               f'<text x="{hx + hw / 2}" y="{y0 + 40}" {FONT} font-size="{min(26, 300 / max(len(title), 1)):.0f}" '
               f'font-weight="bold" fill="url(#title)" text-anchor="middle" letter-spacing="2">{title.upper()}</text>']
        for i, (label, value) in enumerate(stats):
            out.append(_stat(hx + 24, y0 + 74 + i * 62, label, value, size=26))
        out.append(f'<text x="{hx + 24}" y="{y0 + 74 + 3 * 62}" {FONT} font-size="13" fill="#b6f36b" letter-spacing="2">{say["hud_lives"]}</text>')
        out += _hearts(g["lives"], hx + 38, y0 + 74 + 3 * 62 + 26)
    out += _garden(g, x0, y0, cell)
    if g.get("apple"):
        ax, ay = g["apple"]
        out.append(_apple(x0 + ax * cell + cell / 2, y0 + ay * cell + cell / 2, cell * 0.36, "apple"))
    if g.get("gold"):
        ax, ay = g["gold"]["pos"]
        out.append(_apple(x0 + ax * cell + cell / 2, y0 + ay * cell + cell / 2, cell * 0.38, "gold"))
    out += _worm(g, x0, y0, cell)
    if g.get("lost"):
        overlay = overlay or "GAME OVER"
    out.append(_overlay(overlay, x0, y0, g["w"] * cell, g["h"] * cell, size=40 if portrait else 46))
    out.append("</svg>")
    return "".join(out)


def data_url(svg):
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode("utf-8")).decode("ascii")
