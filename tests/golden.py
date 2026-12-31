#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Golden images: every board from the offline demos, compared with an approved set.

    python3 tests/golden.py              check: lists every board that changed, with
                                         before/after/difference pictures in tests/out_golden/
    python3 tests/golden.py approve      accept the current renders as the new approved set

Both board styles are checked: Floodlight (tests/golden/floodlight/) and Classic
(tests/golden/classic/), so moving a board to Floodlight can't quietly change the
Classic look. The compact family for a single 64x32 panel (tests/golden/compact64/)
and the full-height designs for 128x64 (tests/golden/tall128/) have their own sets,
from the demos that can change panel size. Run it before and after any design change: a change you didn't mean
shows up here before it reaches the panel. The approved sets are left out of the
update zip.
"""
import os
import shutil
import subprocess
import sys
import tempfile

from PIL import Image, ImageChops

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PACK_TESTS = os.path.join(ROOT, "premium", "tests")
sys.path.insert(0, ROOT)
from scoreboard import premium  # noqa: E402

# With the premium pack (premium/), its demos join in and the pictures are checked against the
# pack's own approved set (premium/tests/golden): the board as it is with every feature. Without it
# (or with SCOREBOARD_NO_PREMIUM=1), the free board against tests/golden.
PACK = premium.installed()
GOLD = os.path.join(PACK_TESTS if PACK else HERE, "golden")
STYLES = ("floodlight", "classic")
FREE_DEMOS = ["redesign_demo", "demo", "matchday_demo", "sixnations_demo", "golf_demo", "extras_demo", "live_demo",
              "fpl_demo", "celebrate_demo", "us_demo", "round1_demo", "room_demo", "cricket_demo", "evening_demo", "f1_demo"]
PACK_DEMOS = ["programme_demo", "whileout_demo", "group_a_demo", "group_b_demo", "group_c_demo"]
ARC = ["arc_demo", "cups_demo", "cricketshow_demo", "evening_pack_demo", "raceweek_demo", "cricketpast_demo", "dartnight_demo"]   # the match-day arc (release 2), the World Cup and Euros,
# cricket, the rain radar, quiet scenes, race week, cricket's past and last night's darts: 128x32 only, so not in SIZED below
OURS = ["wifi_demo"]               # nothing in them the pack could change: only checked in the board's own set
DEMOS = (FREE_DEMOS[:9] + PACK_DEMOS + ARC + FREE_DEMOS[9:]) if PACK else FREE_DEMOS + OURS
SKIP = {"sheet.png"}
# renders that depend on the real clock: allowed this many changed pixels. None any more: the Spotify
# demo's progress line used to follow the real clock (about 700 pixels a run); it runs on the demo's
# own clock since 2026.10.21.8 (audit P0.5)
VOLATILE = {}
# the compact family: (set name, panel size, Floodlight demos that can change size). The 128x64 designs
# are the pack's (tall.py).
COMPACT = ["redesign_demo", "matchday_demo", "sixnations_demo", "golf_demo", "us_demo"]
SIZED = ([("compact64", "64x32", COMPACT[:4] + PACK_DEMOS + COMPACT[4:]),
          ("tall128", "128x64", ["redesign_demo", "matchday_demo", "us_demo"])] if PACK else
         [("compact64", "64x32", COMPACT)])


def demo_path(d: str) -> str:
    """A demo from the pack's tests, or the board's."""
    p = os.path.join(PACK_TESTS, d + ".py")
    return p if PACK and os.path.exists(p) else os.path.join(HERE, d + ".py")


def render(out: str, style: str):
    env = dict(os.environ, SCOREBOARD_STYLE=style)
    for d in DEMOS:
        r = subprocess.run([sys.executable, demo_path(d), os.path.join(out, d)],
                           capture_output=True, text=True, timeout=900, env=env)
        if r.returncode != 0:
            raise SystemExit("%s failed:\n%s" % (d, r.stderr[-2000:]))


def render_sized(out: str, size: str, demos):
    env = dict(os.environ, SCOREBOARD_STYLE="floodlight")
    for d in demos:
        r = subprocess.run([sys.executable, os.path.join(HERE, "size_demo.py"), d, size, os.path.join(out, d)],
                           capture_output=True, text=True, timeout=900, env=env)
        if r.returncode != 0:
            raise SystemExit("%s at %s failed:\n%s" % (d, size, r.stderr[-2000:]))


def pngs(base: str):
    found = {}
    for root, dirs, files in os.walk(base):
        dirs[:] = [d for d in dirs if d not in ("_data", "_d")]      # caches, not boards
        for f in files:
            if f.endswith(".png") and f not in SKIP:
                rel = os.path.relpath(os.path.join(root, f), base).replace(os.sep, "/")
                found[rel] = os.path.join(root, f)
    return found


def changed_pixels(a: str, b: str) -> int:
    ia, ib = Image.open(a).convert("RGB"), Image.open(b).convert("RGB")
    if ia.size != ib.size:
        return ia.width * ia.height
    bbox = ImageChops.difference(ia, ib).getbbox()
    if not bbox:
        return 0
    diff = ImageChops.difference(ia, ib).convert("L").point(lambda v: 255 if v > 8 else 0)
    return diff.histogram()[255]


def side_by_side(a: str, b: str, out: str):
    ia, ib = Image.open(a).convert("RGB"), Image.open(b).convert("RGB")
    if ib.size != ia.size:                       # a different size: compare against a black canvas of the same
        ib2 = Image.new("RGB", ia.size)
        ib2.paste(ib, (0, 0))
        ib = ib2
    diff = ImageChops.difference(ia, ib).convert("L").point(lambda v: 255 if v > 8 else 0)
    mask = Image.new("RGB", ia.size, (255, 0, 160))
    dimg = Image.new("RGB", ia.size, (0, 0, 0))
    dimg.paste(mask, (0, 0), diff)
    w, h = ia.size
    sheet = Image.new("RGB", (w * 3 + 20, h), (40, 40, 40))
    for i, im in enumerate((ia, ib, dimg)):
        sheet.paste(im, (i * (w + 10), 0))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    sheet.save(out)


def main():
    approve = len(sys.argv) > 1 and sys.argv[1] == "approve"
    report = os.path.join(HERE, "out_golden")
    tmp = tempfile.mkdtemp()
    try:
        for st in STYLES:
            render(os.path.join(tmp, st), st)
        for name, size, demos in SIZED:
            render_sized(os.path.join(tmp, name), size, demos)
        new = pngs(tmp)
        if approve:
            shutil.rmtree(GOLD, ignore_errors=True)
            for rel, path in new.items():
                dst = os.path.join(GOLD, rel)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy(path, dst)
            print("Approved %d board pictures in tests/golden/ (%s)" % (len(new), ", ".join(
                list(STYLES) + [n for n, _, _ in SIZED])))
            return 0
        old = pngs(GOLD)
        if not old:
            print("No approved set yet: run  python3 tests/golden.py approve")
            return 1
        shutil.rmtree(report, ignore_errors=True)
        problems = []
        for rel in sorted(set(old) | set(new)):
            if rel not in new:
                problems.append("gone     " + rel)
                continue
            if rel not in old:
                problems.append("new      " + rel)
                continue
            n = changed_pixels(old[rel], new[rel])
            allowed = next((v for k, v in VOLATILE.items() if k in rel), 0)
            if n > allowed:
                problems.append("changed  %s (%d pixels)" % (rel, n))
                side_by_side(old[rel], new[rel], os.path.join(report, rel))
        print("%d board pictures checked, %d differ" % (len(new), len(problems)))
        for p in problems:
            print("  " + p)
        if problems:
            print("Before / after / difference pictures are in tests/out_golden/. If the change is meant,"
                  " run  python3 tests/golden.py approve")
        return 1 if problems else 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
