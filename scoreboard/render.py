# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Small drawing helpers shared by the boards."""
from __future__ import annotations

from typing import Iterable, List, Optional, Tuple

from PIL import Image, ImageDraw

from . import fonts

WHITE = (255, 255, 255)
GREY = (160, 160, 166)       # was 140: too dim on the panels
DIM = (70, 70, 70)
RED = (255, 40, 40)
GREEN = (40, 220, 80)
YELLOW = (255, 200, 0)
ORANGE = (255, 120, 0)
BLUE = (60, 150, 255)
CYAN = (0, 172, 240)
BLACK = (0, 0, 0)

_RESAMPLE = getattr(Image, "Resampling", Image).LANCZOS


def canvas(w: int, h: int, color=BLACK) -> Image.Image:
    return Image.new("RGB", (w, h), color)


def hex_color(s: Optional[str], default=GREY) -> Tuple[int, int, int]:
    try:
        s = (s or "").lstrip("#")
        if len(s) != 6:
            return default
        return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))
    except ValueError:
        return default


def brighten(c, min_luma: int = 90):
    """Very dark team colours vanish on LEDs; lift them a little."""
    r, g, b = c
    luma = 0.299 * r + 0.587 * g + 0.114 * b
    if luma >= min_luma:
        return c
    if luma < 1:
        return (min_luma, min_luma, min_luma)
    k = min_luma / luma
    return (min(255, int(r * k)), min(255, int(g * k)), min(255, int(b * k)))


def text_centered(img: Image.Image, y: int, text: str, font, color, x0: int = 0, x1: Optional[int] = None):
    x1 = img.width if x1 is None else x1
    w = font.width(text)
    font.draw(img, (x0 + (x1 - x0 - w) // 2, y), text, color)


def text_right(img: Image.Image, y: int, text: str, font, color, right: int):
    font.draw(img, (right - font.width(text), y), text, color)


def truncate(text: str, font, max_width: int) -> str:
    if font.width(text) <= max_width:
        return text
    while text and font.width(text + ".") > max_width:
        text = text[:-1]
    return text + "."


def hstack(images: List[Image.Image], padding: int, height: int) -> Image.Image:
    images = [i for i in images if i is not None]
    if not images:
        return canvas(1, height)
    w = sum(i.width for i in images) + padding * (len(images) - 1)
    out = canvas(w, height)
    x = 0
    for i in images:
        paste(out, i, (x, (height - i.height) // 2))
        x += i.width + padding
    return out


def vstack(images: List[Image.Image], width: int, gap: int = 0) -> Image.Image:
    images = [i for i in images if i is not None]
    h = sum(i.height for i in images) + gap * max(0, len(images) - 1)
    out = canvas(width, max(1, h))
    y = 0
    for i in images:
        paste(out, i, (0, y))
        y += i.height + gap
    return out


def paste(dst: Image.Image, src: Image.Image, xy: Tuple[int, int]):
    if src.mode == "RGBA":
        dst.paste(src, xy, src)
    else:
        dst.paste(src, xy)


def text_strip(parts: Iterable[Tuple[str, tuple]], font, height: int, gap: int = 0) -> Image.Image:
    """Render coloured text segments in a row, vertically centred."""
    parts = [(t, c) for t, c in parts if t]
    w = sum(font.width(t) for t, _ in parts) + gap * max(0, len(parts) - 1)
    # the pixel fonts move on one dot after each piece, so leave room for that
    img = canvas(max(1, w + 2 * len(parts)), height)
    x = 0
    y = (height - font.height) // 2
    for t, c in parts:
        x = font.draw(img, (x, y), t, c) + gap
    end = max(1, x - gap)
    return img.crop((0, 0, max(end, min(w, img.width)), height)) if end < img.width else img


def fit_image(src: Image.Image, box_w: int, box_h: int) -> Image.Image:
    """Scale an image to fit a box, keeping aspect ratio; returns RGBA."""
    src = src.convert("RGBA")
    # trim transparent margins so logos fill the space; ignore faint
    # anti-aliasing/shadow pixels so the visible logo reaches the edges
    bbox = src.getchannel("A").point(lambda a: 255 if a > 60 else 0).getbbox()
    if bbox:
        src = src.crop(bbox)
    scale = min(box_w / src.width, box_h / src.height)
    w, h = max(1, int(round(src.width * scale))), max(1, int(round(src.height * scale)))
    return src.resize((w, h), _RESAMPLE)


def draw_box_badge(w: int, h: int, text: str, color) -> Image.Image:
    """Fallback 'logo': team colour block with the abbreviation."""
    img = canvas(w, h)
    d = ImageDraw.Draw(img)
    c = brighten(color, 60)
    d.rectangle([1, 1, w - 2, h - 2], outline=c)
    inner = tuple(int(v * 0.35) for v in c)
    d.rectangle([2, 2, w - 3, h - 3], fill=inner)
    f = fonts.fit(text, w - 4, ("7x13B", "6x10", "5x7", "4x6"))
    text_centered(img, (h - f.height) // 2, text, f, WHITE)
    return img
