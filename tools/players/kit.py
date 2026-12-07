# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Drawing kit for the title page's LED players (Setup's "You're all set." page), one per sport.

    python3 tools/players/draw_all.py scoreboard/static/players      (needs numpy; not used on the Pi)

Each player is drawn as shaded volumes on a supersampled canvas, then reduced to LED dots.

Shapes are shaded volumes on a supersampled canvas; each pixel keeps a ROLE (what it is) and a SHADE (lighting).
`finish()` reduces the canvas to the LED grid, crops it, and writes {"roles", "levels"} plus previews.
Roles the page recolours from the club's crest: S shirt, H trim, W shorts/trousers, D sock, O sock band.
Fixed roles: K skin, R hair, E eye/brow, B boot, Q boot/gear detail, L ball, P ball detail, M metal, T wood,
V visor/dark gear, N black.
"""
import json, math, os
import numpy as np
from PIL import Image, ImageDraw

ROLES = "SHWDOKRBQLPEMTVN"
S = 10
HU = 112.0
L = np.array([-0.42, -0.55, 0.72]); L /= np.linalg.norm(L)
G = {}


def reset(gw, gh):
    W, H = gw * S, gh * S
    G.update(GW=gw, GH=gh, W=W, H=H, role=np.zeros((H, W), np.uint8), shade=np.zeros((H, W), np.float32))
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    G["xx"] = xx + 0.5; G["yy"] = yy + 0.5


def put(mask, r, sh):
    G["role"][mask] = ROLES.index(r) + 1
    G["shade"][mask] = sh[mask] if isinstance(sh, np.ndarray) else sh


def lambert(nx, ny, nz, amb=0.30, k=0.82, spec=0.10):
    d = nx * L[0] + ny * L[1] + nz * L[2]
    hl = np.clip(d, 0, 1) ** 12 * spec
    return amb + k * np.clip(d, 0, 1) + hl


def tube(A, B, wa, wb, r, bulge=0.0, bt=(0.2, 0.7), side=1, caps=(True, True), dim=1.0, t0=0.0, t1=1.0, clip=None):
    xx, yy = G["xx"], G["yy"]
    A = np.array(A, float); B = np.array(B, float)
    d = B - A; ln = np.linalg.norm(d); d /= ln
    px, py = -d[1], d[0]
    t = ((xx - A[0]) * d[0] + (yy - A[1]) * d[1]) / ln
    u = (xx - A[0]) * px + (yy - A[1]) * py
    tc = np.clip(t, 0, 1)
    wl = (wa + (wb - wa) * tc) * HU
    s = np.clip((tc - bt[0]) / (bt[1] - bt[0]), 0, 1)
    bg = np.sin(np.pi * s) * bulge * HU
    hw = wl / 2 + bg / 2
    c = side * bg / 2
    v = (u - c) / np.maximum(hw, 1e-3)
    m = (t >= t0) & (t <= t1) & (np.abs(v) <= 1)
    if caps[0] and t0 <= 0:
        m |= ((xx - A[0]) ** 2 + (yy - A[1]) ** 2 <= (wa * HU / 2) ** 2)
    if caps[1] and t1 >= 1:
        m |= ((xx - B[0]) ** 2 + (yy - B[1]) ** 2 <= (wb * HU / 2) ** 2)
    if clip is not None:
        m &= clip
    vc = np.clip(v, -1, 1)
    nz = np.sqrt(1 - vc ** 2)
    put(m, r, lambert(px * vc, py * vc, nz) * dim)
    return m


def band(A, B, a, b, w, r, dim=1.0, clip=None):
    """A ring round the limb A-B between fractions a and b (a sleeve hem, a sock band)."""
    A = np.array(A, float); B = np.array(B, float)
    return tube(A + (B - A) * a, A + (B - A) * b, w, w, r, dim=dim, caps=(False, False), clip=clip)


def spline(pts, n=10):
    P = np.array(pts, float)
    k = len(P); poly = []
    for i in range(k):
        p0, p1, p2, p3 = P[i - 1], P[(i) % k], P[(i + 1) % k], P[(i + 2) % k]
        for j in range(n):
            t = j / n
            poly.append(tuple(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3)))
    return poly


def mask_poly(poly):
    im = Image.new("L", (G["W"], G["H"]), 0); ImageDraw.Draw(im).polygon(poly, fill=255)
    return np.array(im) > 127


def blob(pts, r, dim=1.0, centre=None, flat=0.0, clip=None, smooth=True):
    xx, yy = G["xx"], G["yy"]
    P = np.array(pts, float)
    m = mask_poly(spline(pts) if smooth else [tuple(p) for p in P])
    if clip is not None:
        m &= clip
    cx, cy = centre if centre is not None else P.mean(0)
    ex = (P[:, 0].max() - P[:, 0].min()) / 2 + 1; ey = (P[:, 1].max() - P[:, 1].min()) / 2 + 1
    nx = np.clip((xx - cx) / ex, -1, 1); ny = np.clip((yy - cy) / ey, -1, 1)
    nz = np.sqrt(np.clip(1 - nx ** 2 - ny ** 2, 0, 1))
    k = 1 - flat
    put(m, r, lambert(nx * k, ny * k, nz + flat) * dim)
    return m


def ellipse(cx, cy, rx, ry, r, dim=1.0, ang=0.0, clip=None):
    xx, yy = G["xx"], G["yy"]
    c, s = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    dx, dy = xx - cx, yy - cy
    lx, ly = dx * c + dy * s, -dx * s + dy * c
    nx = lx / rx; ny = ly / ry
    q = nx ** 2 + ny ** 2
    m = q <= 1
    if clip is not None:
        m &= clip
    nz = np.sqrt(np.clip(1 - q, 0, 1))
    wx, wy = nx * c - ny * s, nx * s + ny * c          # normal back in screen space
    put(m, r, lambert(wx, wy, nz) * dim)
    return m


def boot(ank, toe, sole_sign, dim=1.0, stripe="H", studs=True, high=0.0, role="B", sole="Q"):
    A = np.array(ank, float); T = np.array(toe, float)
    d = T - A; ln = np.linalg.norm(d); d /= ln
    p = np.array([-d[1], d[0]]) * sole_sign
    def at(s, r): return tuple(A + d * s * ln + p * r * ln)
    shape = [at(-0.24, 0.05), at(-0.22, 0.25), at(0.10, 0.30), at(0.55, 0.27), at(0.86, 0.20), at(1.0, 0.10),
             at(0.97, -0.02), at(0.78, -0.07), at(0.45, -0.15 - high * 0.3), at(0.15, -0.24 - high), at(0.0, -0.28 - high), at(-0.18, -0.22 - high)]
    m = blob(shape, role, dim=dim, flat=0.35)
    sl = [at(-0.22, 0.24), at(0.10, 0.31), at(0.55, 0.28), at(0.88, 0.20), at(0.86, 0.25), at(0.55, 0.34), at(0.10, 0.37), at(-0.22, 0.31)]
    blob(sl, sole, dim=dim * 0.75, flat=0.6)
    if studs:
        for s_ in (-0.12, 0.30, 0.62):
            c = np.array(at(s_, 0.38)); ellipse(c[0], c[1], 0.05 * HU, 0.05 * HU, sole, dim * 0.6)
    if stripe:
        st = [at(0.18, 0.12), at(0.62, 0.02), at(0.70, 0.08), at(0.22, 0.20)]
        blob(st, stripe, dim=dim, flat=0.5)
    return m


def hand(elb, wr, sgn, dim, role="K", size=1.0):
    E = np.array(elb, float); Wr = np.array(wr, float)
    d = Wr - E; d /= np.linalg.norm(d); p = np.array([-d[1], d[0]]) * sgn
    def at(a, b): return tuple(Wr + d * a * HU * size + p * b * HU * size)
    return blob([at(-0.04, -0.12), at(0.20, -0.15), at(0.40, -0.10), at(0.50, 0.00), at(0.42, 0.10), at(0.24, 0.13),
                 at(0.14, 0.20), at(0.04, 0.16), at(-0.04, 0.11)], role, dim=dim)


def fist(c, r=0.17, role="K", dim=1.0):
    return ellipse(c[0], c[1], r * HU, r * 0.9 * HU, role, dim)


def head(hc, tilt_deg, hair=True, k=1.1, face=True, facing=1):
    """A profile head facing right (facing=-1: left), tilted down by tilt_deg. Returns the point function."""
    tilt = math.radians(tilt_deg)
    def hp(x, y):
        x = x * facing
        c, s = math.cos(tilt * facing), math.sin(tilt * facing)
        kk = k * HU
        return (hc[0] + (x * c - y * s) * kk, hc[1] + (x * s + y * c) * kk)
    shape = [hp(-0.36, -0.10), hp(-0.30, -0.40), hp(-0.02, -0.56), hp(0.28, -0.44), hp(0.38, -0.18), hp(0.41, -0.06),
             hp(0.50, 0.05), hp(0.42, 0.12), hp(0.42, 0.22), hp(0.36, 0.33), hp(0.24, 0.42), hp(0.04, 0.40), hp(-0.12, 0.24), hp(-0.30, 0.12)]
    blob(shape, "K", centre=hp(0.0, -0.05))
    if hair:
        hr = [hp(-0.40, -0.06), hp(-0.33, -0.44), hp(-0.02, -0.62), hp(0.30, -0.48), hp(0.37, -0.28), hp(0.22, -0.32),
              hp(0.02, -0.30), hp(-0.10, -0.20), hp(-0.16, -0.02), hp(-0.30, 0.10)]
        blob(hr, "R", centre=hp(-0.05, -0.30))
    if face:
        e = hp(-0.10, 0.02); ellipse(e[0], e[1], 0.08 * HU, 0.11 * HU, "K", 0.7)
        b0 = hp(0.24, -0.15); b1 = hp(0.37, -0.12); tube(b0, b1, 0.05, 0.04, "E", dim=0.5)
        ey = hp(0.31, -0.06); ellipse(ey[0], ey[1], 0.045 * HU, 0.03 * HU, "E", 0.35)
    return hp


def V(*a):
    return np.array(a, float)


# ---------------------------------------------------------------- output
B36 = "0123456789abcdefghijklmnopqrstuvwxyz"
PREVIEW = {"S": (218, 41, 28), "H": (245, 245, 245), "W": (240, 240, 240), "D": (190, 35, 24), "O": (245, 245, 245),
           "K": (214, 160, 120), "R": (52, 40, 34), "B": (236, 236, 240), "Q": (90, 90, 98), "L": (246, 246, 240),
           "P": (40, 40, 46), "E": (60, 40, 36), "M": (176, 180, 188), "T": (176, 124, 70), "V": (40, 44, 54), "N": (34, 34, 38)}


def finish(out, base=None, kit=None, margin=1, extra=None, cell=S):
    role, shade = G["role"], G["shade"]
    GW, GH = int(G["W"] // cell), int(G["H"] // cell)
    roles, levels = [], []
    for gy in range(GH):
        rr, lr = [], []
        for gx in range(GW):
            cr = role[int(gy * cell):int((gy + 1) * cell), int(gx * cell):int((gx + 1) * cell)]
            cs = shade[int(gy * cell):int((gy + 1) * cell), int(gx * cell):int((gx + 1) * cell)]
            c = (cr > 0).mean()
            if c < 0.2:
                rr.append("."); lr.append("0"); continue
            vals = cr[cr > 0]
            rid = np.bincount(vals).argmax()
            b = float(cs[cr > 0].mean()) * min(1.0, 0.35 + c)
            lv = int(max(1, min(35, round(b * 25))))
            rr.append(ROLES[rid - 1]); lr.append(B36[lv])
        roles.append("".join(rr)); levels.append("".join(lr))
    ys = [i for i, r in enumerate(roles) if r.strip(".")]
    xs = [i for r in roles for i, ch in enumerate(r) if ch != "."]
    y0, y1 = max(0, min(ys) - margin), min(GH, max(ys) + margin + 1)
    x0, x1 = max(0, min(xs) - margin), min(GW, max(xs) + margin + 1)
    roles = [r[x0:x1] for r in roles[y0:y1]]; levels = [r[x0:x1] for r in levels[y0:y1]]
    doc = {"roles": roles, "levels": levels}
    if base: doc["base"] = base
    if kit: doc["kit"] = kit
    if extra: doc.update(extra)
    with open(out + ".json", "w") as f:
        json.dump(doc, f, separators=(",", ":"))
    if os.environ.get("NO_PREVIEW"):
        return doc
    preview(doc, out + "_dots.png")
    # smooth render
    pal = dict(PREVIEW); pal.update({k: tuple(v) for k, v in (base or {}).items()})
    sm = np.zeros((G["H"], G["W"], 3), np.uint8)
    for i, ch in enumerate(ROLES):
        m = role == i + 1
        if not m.any(): continue
        c = np.array(pal[ch], float)
        b = np.clip(shade[m], 0, 1.6)[:, None]
        sm[m] = np.clip(np.where(b <= 1, c * b, c + (255 - c) * (b - 1) * 0.6), 0, 255)
    Image.fromarray(sm).resize((G["W"] // 2, G["H"] // 2), Image.LANCZOS).save(out + "_smooth.png")
    return doc


def colour_of(ch, lv, pal):
    c = np.array(pal[ch], float); b = lv / 25
    return tuple(int(v) for v in (c * b if b <= 1 else c + (255 - c) * (b - 1) * 0.6))


def preview(doc, path, kit=None, p=8):
    pal = dict(PREVIEW); pal.update({k: tuple(v) for k, v in (doc.get("base") or {}).items()})
    if kit: pal.update({k: tuple(v) for k, v in kit.items()})
    for k, v in (doc.get("kit") or {}).items():
        if isinstance(v, str):
            r_, _, f = v.partition(":")
            pal[k] = tuple(int(c * float(f or 1)) for c in pal[r_])
        else:
            pal[k] = tuple(v)
    roles, levels = doc["roles"], doc["levels"]
    gh, gw = len(roles), len(roles[0])
    pv = Image.new("RGB", (gw * p, gh * p), (0, 0, 0)); pd = ImageDraw.Draw(pv)
    for y in range(gh):
        for x in range(gw):
            ch = roles[y][x]
            if ch == ".":
                pd.ellipse([x * p + 2, y * p + 2, x * p + p - 2, y * p + p - 2], fill=(16, 16, 18))
            else:
                pd.ellipse([x * p + 1, y * p + 1, x * p + p - 1, y * p + p - 1], fill=colour_of(ch, B36.index(levels[y][x]), pal))
    pv.save(path)
    return pv
