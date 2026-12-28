# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Draws the quiet scenes' pictures (scoreboard/quiet.py), on a computer: the board only plays them.

    python3 tools/make_quiet_art.py          # needs numpy and opencv-python-headless; writes scoreboard/art/quiet_*.png

quiet_fire.png    the log fire: 150 pictures of 128 by 32, one under the other, 12 seconds that join up
quiet_ground.png  the empty ground: dry, the light in the air (white = a lot of it), then 40 pictures of the lamps on a wet pitch

Everything is drawn here from noise and simple shapes; there are no photographs. The Premium scenes are drawn the same
way by the pack's own tools/make_scene_art.py, which borrows this file's helpers."""
import math
import os
import random
import sys

import cv2
import numpy as np
from PIL import Image, ImageDraw

ART = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scoreboard", "art")
W, H, SS = 128, 32, 8
TAU = 2 * math.pi


# ---------------------------------------------------------------- helpers
def arr(im):
    return np.asarray(im.convert("RGB")).astype(np.float32)


def img(a):
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


class Pen:
    """RGBA, w by h dots, drawn eight times the size."""

    def __init__(self, w=W, h=H):
        self.w, self.h = w, h
        self.im = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)

    def pts(self, pts):
        return [(x * SS, y * SS) for x, y in pts]

    def poly(self, col, *pts):
        self.d.polygon(self.pts(pts), fill=col)

    def disc(self, x, y, r, col, ry=None):
        ry = ry or r
        self.d.ellipse(self.pts([(x - r, y - ry), (x + r, y + ry)]), fill=col)

    def line(self, col, w, *pts):
        self.d.line(self.pts(pts), fill=col, width=max(1, int(w * SS)), joint="curve")

    def rect(self, x0, y0, x1, y1, col):
        self.d.rectangle(self.pts([(x0, y0), (x1, y1)]), fill=col)

    def limb(self, a, b, wa, wb, col):
        n = math.hypot(b[0] - a[0], b[1] - a[1]) or 1
        nx, ny = -(b[1] - a[1]) / n / 2, (b[0] - a[0]) / n / 2
        self.poly(col, (a[0] + nx * wa, a[1] + ny * wa), (b[0] + nx * wb, b[1] + ny * wb), (b[0] - nx * wb, b[1] - ny * wb),
                  (a[0] - nx * wa, a[1] - ny * wa))
        self.disc(a[0], a[1], wa / 2, col)
        self.disc(b[0], b[1], wb / 2, col)

    def out(self):
        return self.im.convert("RGBa").resize((self.w, self.h), Image.BOX).convert("RGBA")


def over(im, spr, x=0, y=0):
    o = im.convert("RGB").copy()
    o.paste(spr.convert("RGB"), (int(round(x)), int(round(y))), spr.getchannel("A"))
    return o


def noise(h, w, cy, cx, seed):
    """Smooth noise that joins up at both edges."""
    g = np.random.default_rng(seed).random((cy, cx)).astype(np.float32)
    g = np.pad(g, 2, mode="wrap")
    big = cv2.resize(g, None, fx=w / cx, fy=h / cy, interpolation=cv2.INTER_CUBIC)
    oy, ox = int(2 * h / cy), int(2 * w / cx)
    return big[oy:oy + h, ox:ox + w]


def fbm(h, w, cy, cx, seed, n=4):
    o, a, t = np.zeros((h, w), np.float32), .5, 0
    for i in range(n):
        o += a * noise(h, w, min(h, cy * 2 ** i), min(w, cx * 2 ** i), seed + i)
        t += a
        a *= .5
    return o / t


def samp(tex, x, y):
    h, w = tex.shape[:2]
    return cv2.remap(np.pad(tex, ((0, 1), (0, 1)), mode="wrap"), np.mod(x, w).astype(np.float32), np.mod(y, h).astype(np.float32),
                     cv2.INTER_LINEAR)


def ramp(v, stops):
    xs = [s[0] for s in stops]
    return np.stack([np.interp(v, xs, [s[1][i] for s in stops]) for i in range(3)], -1).astype(np.float32)


def down(a, h=H, w=W):
    return cv2.resize(a.astype(np.float32), (w, h), interpolation=cv2.INTER_AREA)


def grad(top, low, h=H, w=W, p=1.0):
    v = (np.linspace(0, 1, h) ** p)[:, None, None]
    return np.broadcast_to(np.array(top, np.float32) * (1 - v) + np.array(low, np.float32) * v, (h, w, 3)).copy()


def glow(a, x, y, r, col, k=1.0):
    yy, xx = np.mgrid[0:a.shape[0], 0:a.shape[1]]
    d = np.hypot(xx - x, yy - y) / r
    a += (np.exp(-d * d * 2.2) * k)[..., None] * np.array(col, np.float32)
    return a


def film(path, frames, colours=256):
    """Pictures one under the other, in the 256 colours that suit them best (the dark ones count for more)."""
    a = np.concatenate([np.clip(np.asarray(f, np.float32), 0, 255) for f in frames], 0)
    flat = np.sqrt(a.reshape(-1, 3))
    r = np.random.default_rng(1)
    some = flat[r.choice(len(flat), min(len(flat), 90000), replace=False)].astype(np.float32)
    cv2.setRNGSeed(3)
    _, _, mid = cv2.kmeans(some, colours, None, (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, .05), 1, cv2.KMEANS_PP_CENTERS)
    mid = mid[np.argsort(mid.sum(1))]
    idx = np.empty(len(flat), np.uint8)
    for k in range(0, len(flat), 20000):
        idx[k:k + 20000] = ((flat[k:k + 20000, None] - mid[None]) ** 2).sum(-1).argmin(1)
    im = Image.fromarray(idx.reshape(a.shape[:2]), "P")
    im.putpalette([int(round(v)) for v in np.clip(mid ** 2, 0, 255).reshape(-1)])
    im.save(path, optimize=True)
    print("%s: %d pictures, %d KB" % (os.path.basename(path), len(frames), os.path.getsize(path) // 1024))


# ---------------------------------------------------------------- the fire
def logs():
    p = Pen()

    def log(x0, y0, x1, y1, w, face=1):
        n = math.hypot(x1 - x0, y1 - y0)
        ux, uy = (x1 - x0) / n, (y1 - y0) / n
        p.limb((x0, y0), (x1, y1), w + .8, w + .6, (6, 2, 1, 255))
        p.limb((x0, y0), (x1, y1), w, w * .94, (44, 20, 10, 255))
        p.limb((x0 + .6, y0 - w * .24), (x1 - .6, y1 - w * .24), w * .34, w * .32, (150, 66, 22, 255))
        for k in range(6):
            q = (k + .6) / 6
            p.line((14, 5, 2, 255), .45, (x0 + (x1 - x0) * q - 1.6 * ux, y0 + (y1 - y0) * q - w * .02),
                   (x0 + (x1 - x0) * q + 1.4 * ux, y0 + (y1 - y0) * q + w * .26))
        ex, ey = (x1, y1) if face > 0 else (x0, y0)
        p.disc(ex, ey, w * .40, (196, 112, 52, 255), w * .5)
        p.disc(ex, ey, w * .26, (120, 58, 26, 255), w * .33)
        p.disc(ex, ey, w * .11, (206, 124, 60, 255), w * .14)
    log(88, 29.0, 101, 29.6, 4.4)
    log(38, 29.4, 30, 29.8, 4.4)
    log(40, 29.3, 86, 29.0, 5.0)
    log(47, 24.8, 83, 25.8, 4.2)
    return p.out()


def bricks():
    a = np.zeros((H, W, 3), np.float32)
    r = random.Random(4)
    for j in range(8):
        for i in range(-1, 14):
            x0 = i * 10 + (5 if j % 2 else 0)
            v = .8 + .4 * r.random()
            a[j * 4:j * 4 + 3, max(0, x0):max(0, min(128, x0 + 9))] = np.array((92, 40, 26), np.float32) * v
    return a


def fire(n=150, long_=12.0):
    """Every speed goes into 12 seconds a whole number of times, so the end runs into the beginning."""
    ft, fw = fbm(256, 512, 10, 18, 3, 5), fbm(256, 512, 6, 10, 40, 3)
    lg, br = logs(), bricks()
    la, lm = arr(lg), np.asarray(lg.getchannel("A")).astype(np.float32)[..., None] / 255 * .93
    hh, ww = 96, 384
    yy, xx = np.mgrid[0:hh, 0:ww].astype(np.float32)
    up, cx = (hh - 1 - yy) / hh, (xx / ww - .5) * 2
    bed = np.exp(-(cx / .52) ** 4)
    x = np.abs(np.arange(128) - 63.5) / 64
    lit = np.clip((x - .60) * 8, 0, 1)[None, :, None]
    fall = np.clip(1.25 - (np.abs(np.arange(128) - 63.5) - 36) / 30, 0.1, 1.1)[None, :, None]
    turns = lambda k, t: math.sin(TAU * k * t / long_)      # noqa: E731
    out = []
    for f in range(n):
        t = f * long_ / n
        wx = (samp(fw, xx * .9, yy * .8 + t * 64) - .5) * 34 * up
        a1, a2 = samp(ft, (xx + wx) * .95, yy * 1.05 + t * 128), samp(ft, (xx - wx) * 1.7 + 90, yy * 1.6 + t * 192)
        lick = .72 + .36 * samp(fw, xx * 1.1, np.full_like(yy, 40) + t * 256 / 6)
        v = bed * lick * 1.62 - up * 1.12 - (1 - (a1 * .62 + a2 * .38)) * 1.90 + .52
        v = np.clip(v * 1.30, 0, 1) * np.clip((yy - 1) / 12, .25, 1)
        flame = ramp(v, [(0, (0, 0, 0)), (.12, (70, 6, 0)), (.32, (190, 34, 2)), (.55, (255, 96, 6)), (.80, (255, 168, 34)), (1, (255, 226, 128))])
        k = .78 + .22 * turns(17, t) * math.sin(TAU * 10 * t / long_ + 1) + .1 * turns(32, t)
        a = br * lit * fall * (.42 + .5 * k) * np.linspace(.55, 1.05, 32)[:, None, None]
        e = np.zeros((H, W), np.float32)
        r = random.Random(9)
        for i in range(70):
            ex, ey = r.uniform(30, 98), r.choice((27.5, 28.5, 29.5, 30.5, 31))
            s = .45 + .55 * math.sin(TAU * (4 + int(r.random() * 6)) * t / long_ + i * 1.7)
            e[int(min(31, ey)), int(ex)] = max(e[int(min(31, ey)), int(ex)], s)
        a += e[..., None] * np.array((255, 86, 10), np.float32) * .95
        a = np.maximum(a, down(flame) + a * .12)
        a = glow(a, 63.5, 26, 34, (60, 18, 2), .55 * k)
        gl = (.75 + .55 * k) * np.array((1.1, .95, .8), np.float32)
        a = a * (1 - lm) + (la * gl + (e * (np.arange(32) > 26)[:, None])[..., None] * np.array((255, 86, 10)) * .55) * lm
        a = np.clip(a, 0, 255)
        for i in range(16):                                  # the sparks
            r = random.Random(i)
            q = (t / long_ * r.choice((5, 6, 7, 8)) + r.random()) % 1
            px, py = 63 + r.uniform(-22, 22) + math.sin(TAU * 6 * t / long_ + i) * 3 * q, 25 - q * 30
            if 0 <= int(px) < W and 0 <= int(py) < H:
                a[int(py), int(px)] = np.maximum(a[int(py), int(px)], np.array((255, 190, 90)) * (1 - q) ** 1.2)
        out.append(a)
    return out


# ---------------------------------------------------------------- the ground, nobody there
LAMPS = ((9, 40), (45, 58), (83, 70), (119, 88))             # where each stands, and where it's pointing


def pitch():
    a = np.zeros((400, 1000, 3), np.float32)
    for i in range(20):
        a[:, i * 50:i * 50 + 50] = (18, 104, 40) if i % 2 else (14, 84, 32)
    w = (196, 226, 196)
    for q in ((20, 20, 980, 380), (20, 110, 140, 290), (860, 110, 980, 290)):
        cv2.rectangle(a, q[:2], q[2:], w, 7)
    cv2.line(a, (500, 20), (500, 380), w, 7)
    cv2.circle(a, (500, 200), 64, w, 7)
    cv2.circle(a, (500, 200), 7, w, -1)
    return a


def ground():
    a = grad((3, 5, 16), (14, 20, 40))
    p = Pen()
    p.poly((20, 24, 40, 255), (0, 17), (0, 9.4), (16, 8.2), (112, 8.2), (128, 9.4), (128, 17))
    p.poly((40, 46, 70, 255), (0, 9.6), (0, 8.6), (16, 7.4), (112, 7.4), (128, 8.6), (128, 9.6), (112, 8.6), (16, 8.6))
    for i in range(3):
        y = 11 + i * 1.6
        p.line((52 + i * 8, 60 + i * 8, 92 + i * 10, 255), .7, (0, y + .6), (18, y), (110, y), (128, y + .6))
    for x in range(8, 126, 13):
        p.line((14, 16, 28, 255), .5, (x, 9), (x, 15.6))
    a = arr(over(img(a), p.out()))
    yy, xx = np.mgrid[0:17 * 4, 0:128 * 4].astype(np.float32)
    dep = 1 / (0.36 + yy / 4 / 17)
    u, v = 500 + (xx / 4 - 64) * dep * 7.9, 400 * (1 - (dep - 1 / 1.36) / (1 / .36 - 1 / 1.36))
    g = cv2.remap(pitch(), u, v.astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(6, 34, 14))
    a[15:] = down(g, 17, 128) * np.linspace(.85, 1.45, 17)[:, None, None]
    p = Pen()
    for x, _ in LAMPS:
        p.line((60, 66, 88, 255), .8, (x, 9), (x, 2.4))
    a = arr(over(img(a), p.out()))
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    cone = np.zeros((H, W), np.float32)
    for x0, tx in LAMPS:
        d = np.clip(yy - 1.5, .01, 99)
        cone += np.exp(-((xx - (x0 + (tx - x0) * (d / 30))) / (2 + d * .62)) ** 2) * np.exp(-d / 19) * (yy > 1)
    a += (cone * np.where(yy > 15, .45, 1.0))[..., None] * np.array((58, 68, 92), np.float32) * 1.17

    def lamps(b):
        for x0, _ in LAMPS:
            b = glow(b, x0, 1.6, 7.5, (150, 160, 190), .85)
            b[0:3, x0 - 4:x0 + 5] = (255, 252, 236)
            b[0, x0 - 4:x0 + 5] = (226, 228, 226)
            b[2, [x0 - 3, x0 - 1, x0 + 1, x0 + 3]] = (214, 214, 206)
        return b
    tex = fbm(64, 256, 6, 20, 200, 3)
    out = [lamps(a.copy()), np.repeat((np.clip(cone / 1.2, 0, 1) * 255)[..., None], 3, 2)]
    n, long_ = 40, 64 / 9.0
    for f in range(n):                                       # the lamps on wet grass, never quite still
        t = f * long_ / n
        sh = np.clip((samp(tex, xx * 1.5, yy * 3 - t * 9) - .56) * 5, 0, 1) * (yy > 17)
        b = a.copy()
        for x0, _ in LAMPS:
            b += (np.exp(-((xx - (64 + (x0 - 64) * .86)) / 3.4) ** 2) * np.clip((yy - 15) / 8, 0, 1) * (.35 + .65 * sh))[..., None] \
                * np.array((96, 108, 120), np.float32)
        out.append(lamps(b))
    return out


if __name__ == "__main__":
    os.makedirs(ART, exist_ok=True)
    todo = sys.argv[1:] or ["fire", "ground"]
    if "fire" in todo:
        film(os.path.join(ART, "quiet_fire.png"), fire())
    if "ground" in todo:
        film(os.path.join(ART, "quiet_ground.png"), ground())
