# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Crisp crests for LED panels.

A big crest shrunk to 30x30 the normal way turns into soft, blended colours:
grey-ish edges, muddy mixes where two colours meet, half-transparent rims that
show as dim dots. On LEDs every dot is a light, so that blur reads as mess.

`crisp()` shrinks the crest the way a pixel artist would:
  1. pick the crest's few real colours (its palette),
  2. snap the image to those colours at 4x the final size,
  3. shrink 4x4 blocks to one dot each, choosing the colour that fills most of
     the block, with a boost for strongly contrasting detail (white lines,
     gold trim) so thin details survive instead of fading out,
  4. hard edges: each dot is either fully on or off,
  5. tidy up single stray dots, and lift dark colours so they light up.

Pure Python + Pillow (no numpy needed on the Pi); about 0.1 s per crest, and
each size is worked out once and kept in memory.
"""
from __future__ import annotations

from typing import List, Optional, Tuple

from PIL import Image

RGB = Tuple[int, int, int]
# Image.Quantize only exists in Pillow 9.1+; older Pillow (Raspberry Pi OS
# Bullseye has 8.1) takes the plain number - median cut is 0 in every version
MEDIANCUT = getattr(getattr(Image, "Quantize", None), "MEDIANCUT", 0)
K = 4                   # work at 4x the final size


def _luma(c: RGB) -> float:
    return 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]


def _dist2(a: RGB, b: RGB) -> int:
    # weighted RGB distance - close enough to how eyes judge colour
    dr, dg, db = a[0] - b[0], a[1] - b[1], a[2] - b[2]
    return 2 * dr * dr + 4 * dg * dg + 3 * db * db


def _led_colour(c: RGB, sat: float = 1.25, min_luma: int = 70) -> RGB:
    """More saturated, and dark colours (navy, maroon) raised so they actually
    light up. Black stays black - on LEDs that's simply 'off'."""
    r, g, b = c
    if _luma(c) < 28:
        return (0, 0, 0)             # black parts of a crest: LEDs off, like the real thing
    m = (r + g + b) / 3.0
    r, g, b = (m + (r - m) * sat, m + (g - m) * sat, m + (b - m) * sat)
    r, g, b = (max(0.0, min(255.0, v)) for v in (r, g, b))
    lum = _luma((r, g, b))
    if 16 <= lum < min_luma:
        k = min_luma / lum
        r, g, b = r * k, g * k, b * k
    return (int(min(255, r)), int(min(255, g)), int(min(255, b)))


def palette(img: Image.Image, colours: int = 16, shares: bool = False):
    """The crest's real colours. Only 'flat' pixels are used (ones that match
    their neighbours), so the blended edges between two colours don't become
    colours of their own. Then median cut, near-duplicates merged, and specks
    under 0.5% of the crest dropped."""
    small = img.copy()
    small.thumbnail((200, 200), Image.LANCZOS)
    w, h = small.size
    data = list(small.getdata())
    flat, every = [], []
    for y in range(1, h - 1):
        for x in range(1, w - 1):
            p = data[y * w + x]
            if p[3] < 200:
                continue
            c = p[:3]
            every.append(c)
            if all(data[j][3] >= 200 and _dist2(c, data[j][:3]) < 3 * 14 * 14
                   for j in (y * w + x - 1, y * w + x + 1, (y - 1) * w + x, (y + 1) * w + x)):
                flat.append(c)
    px = flat if len(flat) >= 150 else every
    if not px:
        return [((255, 255, 255), 1.0)] if shares else [(255, 255, 255)]
    # bucket similar colours, then median cut for a start and a few rounds of
    # k-means so small but real colours (a black ring, a white line) get their own
    buckets = {}
    for c in px:
        k = (c[0] >> 3, c[1] >> 3, c[2] >> 3)
        b = buckets.get(k)
        if b is None:
            buckets[k] = [1, c[0], c[1], c[2]]
        else:
            b[0] += 1
            b[1] += c[0]
            b[2] += c[1]
            b[3] += c[2]
    pts = [((b[1] / b[0], b[2] / b[0], b[3] / b[0]), b[0]) for b in buckets.values()]
    strip = Image.new("RGB", (len(px), 1))
    strip.putdata(px)
    q = strip.quantize(colors=colours, method=MEDIANCUT)
    raw = q.getpalette() or []
    used = sorted(set(q.getdata()))                # a crest with few colours gives fewer entries
    cents = [tuple(raw[3 * i:3 * i + 3]) for i in used if len(raw) >= 3 * i + 3] or [(255, 255, 255)]
    weights = [0] * len(cents)
    for _ in range(6):
        sums = [[0.0, 0.0, 0.0, 0] for _ in cents]
        for c, n in pts:
            i = min(range(len(cents)), key=lambda j: _dist2(c, cents[j]))
            sm = sums[i]
            sm[0] += c[0] * n
            sm[1] += c[1] * n
            sm[2] += c[2] * n
            sm[3] += n
        cents = [(sm[0] / sm[3], sm[1] / sm[3], sm[2] / sm[3]) if sm[3] else cents[i] for i, sm in enumerate(sums)]
        weights = [sm[3] for sm in sums]
    total = float(sum(weights)) or 1.0
    out: List[RGB] = []
    share: List[float] = []
    for n, c in sorted(zip(weights, cents), reverse=True):
        c = (int(round(c[0])), int(round(c[1])), int(round(c[2])))
        if n / total < 0.005 and out:
            continue
        near = [k for k, o in enumerate(out) if _dist2(c, o) < 3 * 24 * 24]
        if near:
            share[near[0]] += n / total
            continue
        out.append(c)
        share.append(n / total)
    return list(zip(out, share)) if shares else out


def crisp(src: Image.Image, box_w: int, box_h: int, colours: int = 16) -> Image.Image:
    """Fit `src` inside box_w x box_h as crisp LED pixel art (RGBA)."""
    src = src.convert("RGBA")
    bbox = src.getchannel("A").point(lambda a: 255 if a > 60 else 0).getbbox()
    if bbox:
        src = src.crop(bbox)
    scale = min(box_w / src.width, box_h / src.height)
    tw, th = max(1, int(round(src.width * scale))), max(1, int(round(src.height * scale)))
    mid = src.resize((tw * K, th * K), Image.LANCZOS)
    found = palette(src, colours, shares=True)
    pal = [c for c, _ in found]
    # black details are left off (as on the real crest), but a mostly-black crest
    # gets a dark grey body so its shape still shows against the black panel
    led = [(46, 46, 50) if _luma(c) < 28 and sh > 0.2 else _led_colour(c) for c, sh in found]
    lum = [_luma(c) for c in pal]
    W4 = tw * K
    data = list(mid.getdata())
    cache = {}
    idx = []
    for p in data:
        if p[3] < 128:
            idx.append(-1)
            continue
        c = p[:3]
        hit = cache.get(c)
        if hit is None:
            hit = min(range(len(pal)), key=lambda i: _dist2(c, pal[i]))
            cache[c] = hit
        idx.append(hit)
    # 4x4 blocks -> one dot
    out = [-1] * (tw * th)
    for y in range(th):
        for x in range(tw):
            counts = {}
            base = (y * K) * W4 + x * K
            for dy in range(K):
                row = base + dy * W4
                for dx in range(K):
                    i = idx[row + dx]
                    counts[i] = counts.get(i, 0) + 1
            opaque = K * K - counts.pop(-1, 0)
            if opaque < K * K * 0.45:
                continue                     # mostly outside the crest: off
            dom = max(counts, key=counts.get)
            best, score = dom, counts[dom]
            for i, n in counts.items():
                if i != dom and abs(lum[i] - lum[dom]) > 90:
                    s = n * 1.5              # thin bright/dark detail: give it a chance
                    if s > score:
                        best, score = i, s
            out[y * tw + x] = best

    # tidy: a lone dot whose four neighbours all agree on another colour
    def at(x, y):
        return out[y * tw + x] if 0 <= x < tw and 0 <= y < th else -2
    tidy = out[:]
    for y in range(th):
        for x in range(tw):
            n = [at(x - 1, y), at(x + 1, y), at(x, y - 1), at(x, y + 1)]
            v = out[y * tw + x]
            if n[0] == n[1] == n[2] == n[3] and n[0] not in (-2, v) and (v == -1 or n[0] == -1 or
                                                                      abs(lum[v] - lum[n[0]]) < 120):
                tidy[y * tw + x] = n[0]
    res = Image.new("RGBA", (tw, th), (0, 0, 0, 0))
    res.putdata([(0, 0, 0, 0) if i < 0 else led[i] + (255,) for i in tidy])
    return res


def smooth(src: Image.Image, box_w: int, box_h: int) -> Image.Image:
    """The old way (soft shrink), for album art and anything that isn't a crest."""
    from . import render
    from PIL import ImageEnhance
    out = render.fit_image(src, box_w, box_h)
    rgb = out.convert("RGB")
    rgb = ImageEnhance.Color(rgb).enhance(1.25)
    rgb = ImageEnhance.Contrast(rgb).enhance(1.15)
    rgb.putalpha(out.getchannel("A"))
    return rgb


def sharp(src: Image.Image, box_w: int, box_h: int) -> Image.Image:
    """The soft shrink, sharpened, with a hard edge: every dot of the crest fully
    lit (no dim half-lit rim around it), the rest off. Keeps all the detail the
    smooth version has - just less blur."""
    from . import render
    from PIL import ImageEnhance
    out = render.fit_image(src, box_w, box_h)
    alpha = out.getchannel("A")
    rgb = Image.new("RGB", out.size, (0, 0, 0))
    rgb.paste(out.convert("RGB"), (0, 0), alpha.point(lambda v: 255 if v >= 40 else 0))
    rgb = ImageEnhance.Sharpness(rgb).enhance(1.9)
    rgb = ImageEnhance.Color(rgb).enhance(1.25)
    rgb = ImageEnhance.Contrast(rgb).enhance(1.15)
    rgb.putalpha(alpha.point(lambda v: 255 if v >= 110 else 0))
    return rgb


STYLES = ("smooth", "sharp", "crisp")


def pad(img: Image.Image, box_w: int, box_h: int) -> Optional[Image.Image]:
    """A hand-edited crest drawn for a slightly smaller box, centred in a bigger
    one (a 30x30 edit used where 32x32 is asked for). None if it doesn't fit."""
    if img.width > box_w or img.height > box_h:
        return None
    return img
