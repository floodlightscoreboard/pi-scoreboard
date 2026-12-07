# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Server side of the control page's Crests page: list the crests the board has
drawn, render them as LED dots, and load / save / reset hand touch-ups."""
from __future__ import annotations

import hashlib
import io
import logging
import os
import re
import threading
import time
from collections import OrderedDict
from typing import List, Optional, Tuple

from PIL import Image, ImageDraw

from . import render
from .leagues import LEAGUES

log = logging.getLogger(__name__)

SIZES = {"30x30": (30, 30), "24x30": (24, 30)}
HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


def _parse_key(app, key: str) -> Tuple[str, str, str, str]:
    info = app.ctx.logos.seen.get(key)
    if not info:
        raise ValueError("unknown crest")
    return info.get("url") or "", info.get("league") or "", info.get("abbr") or "", info.get("id") or ""


def _size(s: str) -> Tuple[int, int]:
    if s not in SIZES:
        raise ValueError("unknown size")
    return SIZES[s]


def _stamp(path: Optional[str]) -> str:
    try:
        return "%d" % os.stat(path).st_mtime_ns if path else ""
    except OSError:
        return ""


def version(app, key: str) -> str:
    """What the club's pictures are made from - ESPN's address, your replacement and your
    touch-ups - as a short code. The page asks for each picture with it, so the browser keeps
    pictures until one of those changes (no more reloading every crest on every visit)."""
    logos = app.ctx.logos
    info = logos.seen.get(key) or {}
    lg_, ab, tid = info.get("league", ""), info.get("abbr", ""), info.get("id", "")
    parts = [ALGO, info.get("url") or "", _stamp(logos.has_override(lg_, ab, tid))]
    parts += [_stamp(logos.pixel_path(lg_, ab, tid, w, h)) for w, h in SIZES.values()]
    return hashlib.sha1("|".join(parts).encode()).hexdigest()[:10]


def crest_list(app) -> dict:
    """The Crests page's clubs: the ones the board drew in the last 30 days, plus any you've
    touched up, replaced or given a style ("lately"); the rest are listed as older, hidden
    until asked for (Brive, from ESPN's 2022-23 Top 14 table, say)."""
    from .logos import RECENT_DAYS, flag_for_club, today
    logos = app.ctx.logos
    out = []
    for key, info in list(logos.seen.items()):
        lg = LEAGUES.get((info.get("league") or "").lower())
        edited = [s for s, (w, h) in SIZES.items()
                  if os.path.exists(logos.pixel_path(info.get("league", ""), info.get("abbr", ""),
                                                     info.get("id", ""), w, h))]
        url = info.get("url") or ""
        mine = bool(logos.has_override(info.get("league", ""), info.get("abbr", ""), info.get("id", "")))
        style = logos.styles.get(key, "")
        lately = today() - int(info.get("drawn") or 0) <= RECENT_DAYS
        out.append({"key": key, "abbr": info.get("abbr") or "?", "name": info.get("name") or "",
                    "missing": not mine and (not url or flag_for_club(url, info.get("league", ""))),
                    "league": lg.name if lg else info.get("league", ""),
                    "sport": lg.sport if lg else "", "edited": edited, "style": style, "logo": mine,
                    "old": not (lately or edited or mine or style), "v": version(app, key)})
    out.sort(key=lambda c: (not c["edited"], c["sport"], c["league"], c["abbr"], c["name"]))
    warm(app, [c["key"] for c in out if not c["old"]])
    return {"style": logos.style, "crests": out}


# ---------------------------------------------------------------- the pictures, made once
ALGO = "1"                      # bump when the drawing of crests changes
MODES = ("smooth", "sharp", "crisp", "yours")
_make = threading.Lock()        # one picture at a time: the panel keeps its share of the Pi
_mem: "OrderedDict[str, bytes]" = OrderedDict()
_warming = threading.Event()


def _cache_dir(app) -> str:
    d = os.path.join(app.ctx.logos.cache_dir, "crestpage")
    os.makedirs(d, exist_ok=True)
    return d


def picture(app, key: str, size: str, mode: str) -> bytes:
    """The crest as the panel shows it (round dots), for the Crests page: from memory, else
    from disk, else drawn (one at a time) and kept on disk, so each picture is drawn once -
    the pixel-art version takes over half a second on a Pi."""
    if mode not in MODES:
        raise ValueError("unknown style")
    w, h = _size(size)
    name = hashlib.sha1(("%s|%s|%s|%s" % (key, size, mode, version(app, key))).encode()).hexdigest()[:20]
    hit = _mem.get(name)
    if hit is not None:
        _mem.move_to_end(name)
        return hit
    path = os.path.join(_cache_dir(app), name + ".png")
    try:
        with open(path, "rb") as f:
            data = f.read()
    except OSError:
        with _make:
            if os.path.exists(path):
                with open(path, "rb") as f:
                    data = f.read()
            else:
                data = led_png(image(app, key, size, mode), w, h)
                tmp = path + ".tmp"
                with open(tmp, "wb") as f:
                    f.write(data)
                os.replace(tmp, path)
    _mem[name] = data
    while len(_mem) > 600:
        _mem.popitem(last=False)
    return data


def warm(app, keys: List[str]):
    """Draw the pictures the page will ask for, in the background, one every so often."""
    if _warming.is_set():
        return
    _warming.set()

    def run():
        try:
            for k in keys:
                info = app.ctx.logos.seen.get(k)
                if not info:
                    continue
                for m in ("smooth", "sharp", "crisp"):
                    try:
                        picture(app, k, "30x30", m)
                    except Exception as e:  # a strange picture mustn't stop the rest
                        log.debug("crest picture %s %s: %s", k, m, e)
                    time.sleep(0.05)
        finally:
            _warming.clear()
    threading.Thread(target=run, name="crest-pictures", daemon=True).start()


def image(app, key: str, size: str, mode: str) -> Optional[Image.Image]:
    """mode: smooth | sharp | crisp | yours (your touch-up, else what the board shows now)."""
    url, league, abbr, tid = _parse_key(app, key)
    w, h = _size(size)
    if mode in ("smooth", "sharp", "crisp"):
        return app.ctx.logos.get(url or None, (w, h), league, abbr, tid, style=mode)
    p = app.ctx.logos.pixel_path(league, abbr, tid, w, h)
    if os.path.exists(p):
        return Image.open(p).convert("RGBA")
    return app.ctx.logos.get(url or None, (w, h), league, abbr, tid)


def boxed(img: Optional[Image.Image], w: int, h: int) -> Image.Image:
    box = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    if img is not None:
        box.paste(img, ((w - img.width) // 2, (h - img.height) // 2), img)
    return box


_DOTS = {}


def _dots(w: int, h: int, k: int) -> Image.Image:
    """A w x h grid of round dots, k pixels apart (white dots on black), drawn once."""
    m = _DOTS.get((w, h, k))
    if m is None:
        cell = Image.new("L", (k, k), 0)
        ImageDraw.Draw(cell).ellipse([1, 1, k - 1, k - 1], fill=255)
        m = Image.new("L", (w * k, h * k), 0)
        for y in range(h):
            for x in range(w):
                m.paste(cell, (x * k, y * k))
        _DOTS[(w, h, k)] = m
    return m


def led_png(img: Optional[Image.Image], w: int, h: int, k: int = 6) -> bytes:
    """The crest as the panel shows it: round dots on black (half-see-through dots dimmer, as on
    the panel; dark dots where there's no light). Drawn by scaling the crest up and masking it
    with a dot grid - the same picture as one ellipse per dot, many times quicker."""
    b = boxed(img, w, h)
    lit = Image.new("RGB", (w, h), (24, 24, 28))
    a = b.getchannel("A")
    dim = Image.composite(Image.new("RGB", (w, h), (0, 0, 0)), b.convert("RGB"),
                          a.point(lambda v: 255 - v))     # colour x alpha
    lit.paste(dim, (0, 0), a.point(lambda v: 255 if v >= 20 else 0))
    big = lit.resize((w * k, h * k), Image.NEAREST)
    out = Image.new("RGB", (w * k, h * k), (6, 6, 8))
    out.paste(big, (0, 0), _dots(w, h, k))
    buf = io.BytesIO()
    out.save(buf, "PNG")
    return buf.getvalue()


def pixels(app, key: str, size: str, source: str) -> dict:
    w, h = _size(size)
    url, league, abbr, tid = _parse_key(app, key)
    img = boxed(image(app, key, size, source), w, h)
    px = img.load()
    cells = []
    counts = {}
    for y in range(h):
        for x in range(w):
            p = px[x, y]
            if p[3] < 128 or p[:3] == (0, 0, 0):
                cells.append("")
                continue
            c = "#%02x%02x%02x" % p[:3]
            cells.append(c)
            counts[c] = counts.get(c, 0) + 1
    pal = [c for c, _ in sorted(counts.items(), key=lambda kv: -kv[1])][:12]
    for extra in ("#ffffff", "#ffd200", "#e8202e", "#2fb36b", "#3d7bd9"):
        if extra not in pal:
            pal.append(extra)
    edited = os.path.exists(app.ctx.logos.pixel_path(league, abbr, tid, w, h))
    return {"w": w, "h": h, "pixels": cells, "palette": pal, "edited": edited}


def _from_cells(cells: List[str], w: int, h: int) -> Image.Image:
    if not isinstance(cells, list) or len(cells) != w * h:
        raise ValueError("wrong number of dots")
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    data = []
    for c in cells:
        if c and HEX.match(str(c)):
            data.append(tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) + (255,))
        else:
            data.append((0, 0, 0, 0))
    img.putdata(data)
    return img


def save(app, key: str, size: str, cells: List[str]) -> str:
    w, h = _size(size)
    url, league, abbr, tid = _parse_key(app, key)
    img = _from_cells(cells, w, h)
    if img.getchannel("A").getbbox() is None:
        raise ValueError("the crest is empty")
    path = app.ctx.logos.pixel_path(league, abbr, tid, w, h)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp.png"
    img.save(tmp)
    os.replace(tmp, path)
    app.ctx.logos.forget(key)
    return path


def set_style(app, key: str, style: str):
    _parse_key(app, key)
    app.ctx.logos.set_crest_style(key, style)


def reset(app, key: str, size: str) -> bool:
    w, h = _size(size)
    url, league, abbr, tid = _parse_key(app, key)
    path = app.ctx.logos.pixel_path(league, abbr, tid, w, h)
    if os.path.exists(path):
        os.remove(path)
    app.ctx.logos.forget(key)
    return True


def preview_scene(app, key: str, size: str, cells: Optional[List[str]]):
    """Before and after on the panel: the old soft shrink on the left, the new
    (or your edit) on the right, like a score card."""
    from . import style
    from .scenes import Static
    w, h = _size(size)
    W, H = app.display.width, app.display.height
    old = boxed(image(app, key, size, "smooth"), w, h)
    new = _from_cells(cells, w, h) if cells else boxed(image(app, key, size, "yours"), w, h)
    img = render.canvas(W, H)
    img.paste(old, (1, (H - h) // 2), old)
    img.paste(new, (W - w - 1, (H - h) // 2), new)
    fl, fb = style.label_font(), style.bold_font()
    x0, x1 = w + 2, W - w - 2
    render.text_centered(img, 4, "BEFORE", fl, render.GREY, x0, (x0 + x1) // 2)
    render.text_centered(img, 4, "AFTER", fl, style.AMBER, (x0 + x1) // 2, x1)
    _, _, abbr, _ = _parse_key(app, key)
    render.text_centered(img, 14, abbr.upper(), fb, render.WHITE, x0, x1)
    render.text_centered(img, 25, "CREST CHECK", fl, render.DIM, x0, x1)
    return Static(img, 12.0)
