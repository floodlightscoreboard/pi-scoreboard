#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Fit check (audit P1.2): every piece of text the demos draw is recorded, and the run
lists text that runs off its picture, words cut part-way by design.fit, and lines of text
drawn over each other.

    python3 tests/fitcheck.py                 # every demo, Floodlight, 128x32 (and 64x32 / 128x64)
    python3 tests/fitcheck.py --json out.json

Used by tests/fit_test.py (the acceptance check: no clipped words and no overlaps in any
board the golden pictures cover). A demo is run in a child process with the drawing
functions wrapped (tests/fitcheck.py --child <demo> <size> <style>).
"""
import json
import os
import subprocess
import sys
import tempfile
import traceback
import weakref

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DEMOS = ["redesign_demo", "demo", "matchday_demo", "sixnations_demo", "golf_demo", "extras_demo", "live_demo",
         "fpl_demo", "celebrate_demo", "programme_demo", "whileout_demo", "group_a_demo", "group_b_demo", "group_c_demo"]
SIZED = [("64x32", ["redesign_demo", "matchday_demo", "sixnations_demo", "golf_demo", "programme_demo", "whileout_demo", "group_a_demo", "group_b_demo", "group_c_demo"]),
         ("128x64", ["redesign_demo", "matchday_demo"])]
SLIDING = {"celebrate:banner", "fullcelebrate:banner"}        # animations that slide text in from the edge on purpose
SKIP_FILES = ("pixelfont.py", "fonts.py", "design.py", "render.py", "style.py", "fitcheck.py")


def _where():
    """The scoreboard function that asked for the text (file:function)."""
    for fr in reversed(traceback.extract_stack()[:-2]):
        base = os.path.basename(fr.filename)
        if base.endswith(".py") and base not in SKIP_FILES and "scoreboard" in fr.filename:
            return "%s:%s" % (base[:-3], fr.name)
    for fr in reversed(traceback.extract_stack()[:-2]):
        base = os.path.basename(fr.filename)
        if base not in SKIP_FILES:
            return "%s:%s" % (base[:-3], fr.name)
    return "?"


def child(demo, size, style):
    sys.path.insert(0, ROOT)
    sys.path.insert(0, HERE)
    os.environ["SCOREBOARD_STYLE"] = style
    from scoreboard import design, fonts, pixelfont
    issues = []
    texts = {}                                   # id(img) -> (weakref, [(x0, y0, x1, y1, text, where)])
    slides = {}                                  # (where, text, W) -> (leftmost x, width): sliding text

    def note(img, x, y, w, h, s, where):
        k = id(img)
        ent = texts.get(k)
        if ent is None or ent[0]() is not img:
            try:
                ent = texts[k] = (weakref.ref(img), [])
            except TypeError:
                return
        box = (x, y, x + w - 1, y + h - 1)
        W, H = img.size
        # strips made to scroll or be cropped are exactly as wide as their text: only real canvases count
        if not design.floodlight():
            return                              # the old style, kept only for comparison (T4)
        if where in SLIDING:                             # judged where it comes to rest (its leftmost place)
            k2 = (where, s, W)
            if k2 not in slides or x < slides[k2][0]:
                slides[k2] = (x, w)
            return
        sliding = False
        if W >= 32 and H >= 16 and w > 0 and (x < 0 or x + w > W) and x < W and x + w > 0 and s.strip() \
                and not sliding:
            issues.append({"kind": "off the picture", "text": s, "where": where, "x": x, "w": w, "W": W})
        for b in ent[1]:
            ix = min(box[2], b[0][2]) - max(box[0], b[0][0])
            iy = min(box[3], b[0][3]) - max(box[1], b[0][1])
            if ix >= 0 and iy >= 0 and s.strip() and b[1].strip() and b[0] != box:
                issues.append({"kind": "overlap", "text": s, "other": b[1], "where": where, "other_where": b[2],
                               "box": box, "other_box": b[0]})
        ent[1].append((box, s, where))

    def wrap(cls, height):
        orig = cls.draw

        def draw(self, img, xy, text, color, spacing=0):
            try:
                w = self.width(text, spacing)
                # ink rows only: from the cap top to the baseline (descenders may touch the next line)
                top = getattr(self, "ascent", height(self)) - (getattr(self, "cap", None) or height(self))
                note(img, xy[0], xy[1] + max(0, top), w, min(height(self), getattr(self, "ascent", height(self))),
                     text, _where())
            except Exception:
                pass
            return orig(self, img, xy, text, color, spacing)
        cls.draw = draw

    orig_box = design.box

    def box(img, x0, y0, x1, y1, col):
        # painting black over text clears it (the Ladder's slide does this for the column that moves)
        if tuple(col)[:3] == (0, 0, 0):
            ent = texts.get(id(img))
            if ent is not None and ent[0]() is img:
                ent[1][:] = [t for t in ent[1] if t[0][2] < x0 or t[0][0] > x1 or t[0][3] < y0 or t[0][1] > y1]
        return orig_box(img, x0, y0, x1, y1, col)
    design.box = box
    wrap(pixelfont.PixelFont, lambda f: f.ascent)
    wrap(fonts.BDFFont, lambda f: f.ascent)
    orig_fit = design.fit

    def fit(s, role, width):
        out = orig_fit(s, role, width)
        whole = (s or "").strip()
        if out != whole and out and len(out) < len(whole) and whole.startswith(out):
            nxt = whole[len(out):len(out) + 1]
            if out[-1:].isalnum() and nxt.isalnum():
                issues.append({"kind": "cut mid-word", "text": whole, "shown": out, "where": _where()})
        return out
    design.fit = fit
    import runpy
    out = tempfile.mkdtemp()
    if size:
        sys.argv = ["size_demo.py", demo, size, out]
        path = os.path.join(HERE, "size_demo.py")
    else:
        sys.argv = [demo + ".py", out]
        path = os.path.join(HERE, demo + ".py")
    import io
    import contextlib
    with contextlib.redirect_stdout(io.StringIO()):
        try:
            runpy.run_path(path, run_name="__main__")
        except SystemExit:
            pass
    for (where, s, W), (x, w) in slides.items():
        if s.strip() and (x < 0 or x + w > W):
            issues.append({"kind": "off the picture", "text": s, "where": where, "x": x, "w": w, "W": W})
    print(json.dumps(issues))


def run_all(styles=("floodlight",)):
    jobs = [(d, "", s) for s in styles for d in DEMOS] + [(d, size, "floodlight") for size, ds in SIZED for d in ds]
    from concurrent.futures import ThreadPoolExecutor

    def one(job):
        d, size, style = job
        r = subprocess.run([sys.executable, os.path.abspath(__file__), "--child", d, size, style],
                           capture_output=True, text=True, timeout=1800, cwd=ROOT)
        last = (r.stdout.strip().splitlines() or ["[]"])[-1]
        try:
            found = json.loads(last)
        except ValueError:
            found = [{"kind": "demo failed", "text": r.stderr[-600:], "where": d}]
        tag = "%s%s%s" % (d, "@" + size if size else "", "" if style == "floodlight" else "/" + style)
        return [dict(i, demo=tag) for i in found]
    with ThreadPoolExecutor(4) as ex:
        res = list(ex.map(one, jobs))
    out, seen = [], set()
    for lst in res:
        for i in lst:
            key = (i["kind"], i.get("text"), i.get("other"), i.get("where"))
            if key not in seen:
                seen.add(key)
                out.append(i)
    return out


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--child":
        child(sys.argv[2], sys.argv[3], sys.argv[4])
        sys.exit(0)
    found = run_all()
    if "--json" in sys.argv:
        with open(sys.argv[sys.argv.index("--json") + 1], "w") as f:
            json.dump(found, f, indent=1)
    for i in found:
        print("%-16s %-28s %-34s %s" % (i["kind"], i["demo"], i["where"],
                                        repr(i.get("text"))[:60] + (" / " + repr(i.get("other"))[:40] if i.get("other") else "")
                                        + ("  -> " + repr(i["shown"]) if i.get("shown") else "")))
    print("%d found" % len(found))
