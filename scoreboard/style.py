# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Shared look for the redesigned boards (Oct 2026 redesign).

One job per colour: white data, grey secondary, green live / up, red changed
score / down, amber times and labels, yellow your team. Three text sizes at
most: 4x6 for labels, 5x7-6x10 for names and data, a big face for the one
number that matters.
"""
from __future__ import annotations

from PIL import Image, ImageDraw

from . import fonts, render

AMBER = (255, 176, 0)
LINE = (58, 61, 68)          # dividers
FAV = (255, 225, 74)         # your team
WHITE, GREY, GREEN, RED, CYAN = render.WHITE, render.GREY, render.GREEN, render.RED, render.CYAN

# Font sets (config.yaml  fontSet: ...). Roles: small = tables and labels,
# data = names and dates, bold = things to read from across the room,
# clock = the big clock digits, status = FT / HT / live minute under a score.
FONT_SETS = {
    "brochure": {"small": "pix3x5", "data": "pix5x7", "bold": "pix5x7b", "clock": "pix5x7x2", "status": "7x13B"},
    "arcade": {"small": "silkb", "data": "ps2p", "bold": "ps2p", "clock": "9x18B", "status": "ps2p"},
    "silkscreen": {"small": "silk", "data": "silkb", "bold": "silkb", "clock": "9x18B", "status": "7x13B"},
    "classic": {"small": "tom-thumb", "data": "5x8", "bold": "pix5x7b", "clock": "9x18B", "status": "7x13B"},
}
SET = dict(FONT_SETS["brochure"])


def set_font_set(name):
    SET.clear()
    SET.update(FONT_SETS.get(str(name or "brochure").lower(), FONT_SETS["brochure"]))


def role(name):
    return fonts.font(SET[name])


def label_font():
    return role("small")


def data_font():
    return role("data")


def bold_font():
    return role("bold")


def fit_font(text: str, width: int, bold: bool = False):
    """Bold 5x7 if asked and it fits, then regular 5x7, then the small 3x5 one."""
    cands = ([bold_font()] if bold else []) + [data_font(), label_font()]
    for f in cands:
        if f.width(text) <= width:
            return f
    return cands[-1]


def clip(text: str, font, width: int) -> str:
    """Cut text to fit without the trailing dot (cleaner for names)."""
    text = text.strip()
    while text and font.width(text) > width:
        text = text[:-1]
    return text.rstrip(" .-")


def _sat(c):
    return max(c) - min(c)


def logo_colours(img):
    """The two main colours of a logo (ignoring transparent, near-black and near-white)."""
    if img is None:
        return []
    small = img.convert("RGBA").resize((16, 16))
    counts = {}
    for r, g, b, a in small.getdata():
        if a < 128 or max(r, g, b) < 40:
            continue
        key = (r // 32 * 32 + 16, g // 32 * 32 + 16, b // 32 * 32 + 16)
        counts[key] = counts.get(key, 0) + 1
    ranked = sorted(counts, key=lambda k: -counts[k])
    out = []
    for c in ranked:
        if all(sum(abs(a - b) for a, b in zip(c, o)) > 120 for o in out):
            out.append(c)
        if len(out) == 2:
            break
    return out


def team_colours(cols):
    """Up to two display colours for a team, the more colourful one first, all
    lifted so dark kits still show on the LEDs."""
    cs = [c for c in cols if c]
    cs.sort(key=lambda c: -_sat(c))
    out = []
    for c in cs:
        c = render.brighten(c, 90)
        if all(sum(abs(a - b) for a, b in zip(c, o)) > 90 for o in out):
            out.append(c)
    return out[:2] or [render.GREY]


def colour_bar(img, x, y, h, cols, w=3):
    """Team colours as a small striped bar, first colour on top (up to three)."""
    cols = (list(cols) or [render.GREY])[:3]
    n = len(cols)
    yy = y
    for i, c in enumerate(cols):
        hh = h // n + (1 if i < h % n else 0)
        img.paste(c, (x, yy, x + w, yy + hh))
        yy += hh


# Club colours as they read best on the LEDs (top to bottom of the bar). Matched on
# the start of the club name, or its code. Override or add any in config.yaml:
#   teamColours:
#     Harlequins: ["#2e9b48", "#4d8bff", "#8a5a2b"]
KITS = {
    "bath": ["#2f6bff", "#ffffff"],
    "bristol": ["#1f3fbf", "#ffffff"],
    "exeter": ["#ffffff", "#7a7a7a"],
    "gloucester": ["#e8202e", "#ffffff"],
    "harlequins": ["#2e9b48", "#4d8bff", "#8a5a2b"],
    "leicester": ["#1d9a4a", "#e8202e", "#ffffff"],
    "newcastle": ["#e8202e", "#ffffff"],
    "northampton": ["#1d9a4a", "#e8b923"],
    "sale": ["#3a6dff", "#ffffff"],
    "saracens": ["#e8202e"],
    # Six Nations
    "england": ["#ffffff", "#e8202e"],
    "france": ["#2047ff", "#ffffff"],
    "ireland": ["#1d9a4a"],
    "italy": ["#3a8dff"],
    "scotland": ["#2a4fe0", "#ffffff"],
    "wales": ["#e8202e", "#ffffff"],
}
# Football clubs (English leagues), kept apart from the rugby list so Bristol Bears
# and Bristol City, or Leicester Tigers and Leicester City, never get mixed up.
# Claret is pushed towards red-purple and navy towards blue so they read on LEDs;
# black becomes dark grey so the stripe still shows.
FOOTBALL_KITS = {
    "arsenal": ["#e8202e", "#ffffff"],
    "aston villa": ["#a0154a", "#6cc0ff"],
    "bournemouth": ["#e8202e", "#3a3a3a"],
    "brentford": ["#e8202e", "#ffffff"],
    "brighton": ["#2a63ff", "#ffffff"],
    "burnley": ["#a0154a", "#6cc0ff"],
    "chelsea": ["#1f4fff", "#ffffff"],
    "crystal palace": ["#2a5bff", "#e8202e"],
    "everton": ["#2047ff", "#ffffff"],
    "fulham": ["#ffffff", "#3a3a3a"],
    "hull": ["#ffa000", "#3a3a3a"],
    "ipswich": ["#2047ff", "#ffffff"],
    "leeds": ["#ffffff", "#ffd200", "#2047ff"],
    "leicester city": ["#2047ff", "#ffffff"],
    "liverpool": ["#e8202e", "#ffffff"],
    "manchester city": ["#5fb4ff", "#ffffff"],
    "man city": ["#5fb4ff", "#ffffff"],
    "manchester united": ["#e8202e", "#ffffff"],
    "man united": ["#e8202e", "#ffffff"],
    "man utd": ["#e8202e", "#ffffff"],
    "middlesbrough": ["#e8202e", "#ffffff"],
    "newcastle united": ["#ffffff", "#3a3a3a"],
    "newcastle": ["#ffffff", "#3a3a3a"],
    "norwich": ["#ffd200", "#1d9a4a"],
    "nottingham forest": ["#e8202e", "#ffffff"],
    "nott'm forest": ["#e8202e", "#ffffff"],
    "sheffield united": ["#e8202e", "#ffffff"],
    "sheffield wednesday": ["#2047ff", "#ffffff"],
    "southampton": ["#e8202e", "#ffffff"],
    "sunderland": ["#e8202e", "#ffffff"],
    "tottenham": ["#ffffff", "#2a3cff"],
    "spurs": ["#ffffff", "#2a3cff"],
    "watford": ["#ffd200", "#e8202e"],
    "west brom": ["#2a3cff", "#ffffff"],
    "west ham": ["#a0154a", "#6cc0ff"],
    "wolverhampton": ["#ffb000", "#3a3a3a"],
    "wolves": ["#ffb000", "#3a3a3a"],
    "coventry": ["#6cc0ff", "#ffffff"],
    "derby": ["#ffffff", "#3a3a3a"],
    "stoke": ["#e8202e", "#ffffff"],
    "swansea": ["#ffffff", "#3a3a3a"],
    "cardiff": ["#2047ff", "#e8202e"],
    "bristol city": ["#e8202e", "#ffffff"],
    "qpr": ["#2047ff", "#ffffff"],
    "millwall": ["#2047ff", "#ffffff"],
    "portsmouth": ["#2047ff", "#ffffff"],
    "preston": ["#ffffff", "#2a3cff"],
    "blackburn": ["#2047ff", "#ffffff"],
    "oxford": ["#ffd200", "#2a3cff"],
    "plymouth": ["#1d9a4a", "#ffffff"],
    "luton": ["#ff7a00", "#2a3cff"],
    "charlton": ["#e8202e", "#ffffff"],
    "wrexham": ["#e8202e", "#ffffff"],
    "birmingham": ["#2047ff", "#ffffff"],
}
_kit_overrides = {}
SHIRTS = ("plain", "stripes", "hoops", "halves")
_shirt_overrides = {}


def set_team_shirts(cfg_map):
    """teamShirts in config.yaml (the Colours page): <club>: plain / stripes / hoops / halves, for the
    shirts on the scorer banners (W18, Premium)."""
    _shirt_overrides.clear()
    for k, v in (cfg_map or {}).items():
        if str(v).lower() in SHIRTS:
            _shirt_overrides[str(k).strip().lower()] = str(v).lower()


def shirt_for(*names):
    """Your shirt pattern for a club (the Colours page), or None."""
    keys = [str(n).strip().lower() for n in names if n]
    return _match(keys, _shirt_overrides)


def set_team_colours(cfg_map):
    _kit_overrides.clear()
    for k, v in (cfg_map or {}).items():
        vals = v if isinstance(v, (list, tuple)) else [v]
        cols = [render.hex_color(str(c), None) for c in vals]
        cols = [c for c in cols if c]
        if cols:
            _kit_overrides[str(k).strip().lower()] = cols


def _match(keys, table):
    # exact names first, then "starts with", then first word - so a longer, more
    # exact entry ("leicester city") wins over a looser one
    for test in (lambda k, n: k == n, lambda k, n: k.startswith(n + " "), lambda k, n: k.split(" ")[0] == n):
        for k in keys:
            for name, cols in table.items():
                if test(k, name):
                    return cols
    return None


def kit_source(*names, sport: str = "rugby"):
    """(colours, where they came from) - "yours" (teamColours in config.yaml or the
    Colours page) or "built-in" - or (None, "") if neither knows the club."""
    keys = [str(n).strip().lower() for n in names if n]
    hit = _match(keys, _kit_overrides)
    if hit:
        return [render.brighten(c, 70) for c in hit], "yours"
    table = {"rugby": KITS, "soccer": FOOTBALL_KITS}.get(sport)
    if table:
        hit = _match(keys, table)
        if hit:
            return [render.brighten(render.hex_color(c), 70) for c in hit], "built-in"
    return None, ""


def kit_for(*names, builtin: bool = True, sport: str = "rugby"):
    """Your colours or the built-in ones for a club, or None."""
    cols, src = kit_source(*names, sport=sport if builtin else "")
    return cols


_lifted = {}


def lift(img, min_luma: int = 75):
    """Dark logos (the Premier League lion, navy crests) nearly vanish on LEDs:
    raise dark colours to a visible brightness, keeping their hue. Pure black
    details stay black. Cached per logo."""
    if img is None:
        return None
    key = id(img)
    hit = _lifted.get(key)
    if hit is not None and hit[0] is img:
        return hit[1]
    out = img.copy()
    px = out.load()
    has_a = out.mode == "RGBA"
    for y in range(out.height):
        for x in range(out.width):
            p = px[x, y]
            if has_a and p[3] < 40:
                continue
            r, g, b = p[0], p[1], p[2]
            luma = 0.299 * r + 0.587 * g + 0.114 * b
            if 14 <= luma < min_luma:
                k = min_luma / luma
                q = (min(255, int(r * k)), min(255, int(g * k)), min(255, int(b * k)))
                px[x, y] = q + ((p[3],) if has_a else ())
    if len(_lifted) > 400:
        _lifted.clear()
    _lifted[key] = (img, out)
    return out


def dim(c, k: float):
    return tuple(int(v * k) for v in c)


def band(img: Image.Image, y: int, h: int, color, k: float = 0.45):
    """Thin coloured header band."""
    img.paste(dim(color, k), (0, y, img.width, y + h))


def vline(img: Image.Image, x: int, y0: int, y1: int, color=LINE):
    img.paste(color, (x, y0, x + 1, y1))


def arrow(img: Image.Image, x: int, y: int, up: bool, color, size: int = 5):
    """Solid triangle, `size` wide, top-left at (x, y)."""
    d = ImageDraw.Draw(img)
    h = (size + 1) // 2
    if up:
        d.polygon([(x, y + h), (x + size - 1, y + h), (x + (size - 1) // 2, y)], fill=color)
    else:
        d.polygon([(x, y), (x + size - 1, y), (x + (size - 1) // 2, y + h)], fill=color)
    return x + size


def live_dot(img: Image.Image, x: int, y: int, color=GREEN):
    img.paste(color, (x, y, x + 2, y + 2))


def team_color(hex_str: str, fallback=GREY):
    return render.brighten(render.hex_color(hex_str, fallback), 90)


def swatch(img: Image.Image, x: int, y: int, h: int, color, w: int = 2):
    img.paste(color, (x, y, x + w, y + h))


def logo_box(logos, url, w: int, h: int, league: str, abbr: str = "", team_id: str = "",
             fallback_text: str = "", fallback_color=AMBER, name: str = "") -> Image.Image:
    """A logo fitted and centred in a w x h black box, or an outlined text badge. In a retro look
    (looks.py), a block in the club's colour."""
    from . import looks
    if looks.on() and fallback_text:
        blk = looks.crest(w, h, fallback_text, fallback_color)
        if blk is not None:
            return blk
    box = render.canvas(w, h)
    logo = lift(logos.get(url or None, (w, h), league, abbr, team_id, name=name))
    if logo is not None:
        render.paste(box, logo, ((w - logo.width) // 2, (h - logo.height) // 2))
        return box
    if fallback_text:
        from . import badges
        if badges.wanted((w, h), getattr(logos, "small", "badge")):
            b = badges.shield((w, h), [fallback_color], fallback_text)   # no crest: the badge, not a box
            box.paste(b, (0, 0), b)
            return box
        return render.draw_box_badge(w, h, fallback_text, fallback_color)
    return box


def marquee_offset(text_w: int, avail: int, t: float, delay: float, pause: float) -> int:
    """Offset for text that only scrolls when too long: hold, scroll to the end, hold."""
    over = text_w - avail
    if over <= 0 or t <= pause:
        return 0
    return min(over, int((t - pause) / max(0.005, delay)))


def marquee_time(text_w: int, avail: int, delay: float, pause: float, minimum: float) -> float:
    over = max(0, text_w - avail)
    return max(minimum, pause * 2 + over * delay) if over else minimum


def draw_marquee(img, font, text, x, y, avail, color, t, delay, pause):
    """Draw text clipped to `avail` px, scrolling if it doesn't fit."""
    w = font.width(text)
    strip = render.canvas(max(1, w), font.height)
    font.draw(strip, (0, 0), text, color)
    off = marquee_offset(w, avail, t, delay, pause)
    img.paste(strip.crop((off, 0, off + avail, font.height)), (x, y))
