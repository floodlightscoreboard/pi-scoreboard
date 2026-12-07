#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Offline check of the score celebrations and countdowns (no internet, no LEDs).

    python3 tests/celebrate_demo.py out_dir

Simulates a Saints game and a United game changing score, checks the right
animations are queued, and writes every animation to an animated GIF.
"""
import os
import sys
import time
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

from PIL import Image, ImageDraw  # noqa: E402

import demo  # noqa: E402  (fake logos etc.)
from scoreboard.app import App  # noqa: E402

TEAMS = dict(demo.TEAMS)
TEAMS["360"] = ("MUN", "Manchester United", "da291c")
demo.TEAMS.update(TEAMS)

STATE = {"prem": None, "epl": None, "days": {}}


def rugby(hs, as_, state, plays=()):
    ev = demo.event("901", "2026-10-24T14:00Z", "25907", "25898", hs, as_, state, "52'", "52'")
    ev["competitions"][0]["details"] = list(plays)
    return {"leagues": [{"name": "Prem"}], "events": [ev]}


def soccer(hs, as_, state, plays=()):
    ev = demo.event("902", "2026-10-24T14:00Z", "360", "363", hs, as_, state, "67'", "67'", sport="soccer")
    ev["competitions"][0]["details"] = list(plays)
    return {"leagues": [{"name": "EPL"}], "events": [ev]}


def override(key):
    if "/rugby/267979/scoreboard" in key:
        return STATE["prem"]
    if "/soccer/eng.1/scoreboard" in key:
        if "dates=" in key and STATE["days"]:
            d = key.split("dates=")[1][:8]
            return STATE["days"].get(d, {"events": []})
        return STATE["epl"]
    if "/scoreboard" in key:
        return {"events": []}
    return demo.override(key)


CONFIG = """
timezone: Europe/London
display: {rows: 32, cols: 128}
dataDir: %s
sportsDefaults:
  favoriteTeams: [Northampton Saints, Manchester United]
  previousDays: 0
  advanceDays: 0
celebrations:
  enabled: true
# the demos show every board every time round (the calmer rotation is measured by rotation_time.py)
rotation: {weatherWhenItMatters: false, newsEvery: 1, tablesEvery: 1, fplWeekends: false, stocksMarketHours: false, reportTimes: 0, fplLeaguesTakeTurns: false}
boards:
  - {type: league, league: prem}
  - {type: league, league: epl}
  - {type: countdown, team: Manchester United, leagues: [epl, ucl]}
"""

P = 4
_dot = Image.new("L", (P, P), 0)
ImageDraw.Draw(_dot).ellipse([0, 0, P - 1, P - 1], fill=255)


def led(img):
    W, H = img.size
    mask = Image.new("L", (W * P, H * P), 0)
    for y in range(0, H * P, P):
        for x in range(0, W * P, P):
            mask.paste(_dot, (x, y))
    big = img.resize((W * P, H * P), Image.NEAREST)
    out = Image.new("RGB", big.size, (10, 10, 10))
    out.paste(big, (0, 0), mask)
    return out


def save_gif(scene, path):
    frames, delay = [], 50
    t0 = time.monotonic()
    for img, d in scene.frames(128, 32):
        frames.append(img.copy())
        delay = int(d * 1000)
    gen = time.monotonic() - t0
    frames += [frames[-1]] * 20
    fr = [led(f).convert("P", palette=Image.ADAPTIVE, colors=255) for f in frames]
    fr[0].save(path, save_all=True, append_images=fr[1:], duration=delay, loop=0, disposal=2)
    return len(frames) - 20, gen


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "out_celebrate")
    os.makedirs(out, exist_ok=True)
    data = os.path.join(out, "_data")
    import shutil
    shutil.rmtree(data, ignore_errors=True)
    cfg = os.path.join(out, "_config.yaml")
    open(cfg, "w").write(CONFIG % data)
    app = App(cfg, preview=True)
    app.ctx.http.override = override
    from zoneinfo import ZoneInfo
    app.ctx.clock.freeze(datetime(2026, 10, 24, 15, 40, tzinfo=ZoneInfo("Europe/London")))
    prem, epl, cd = app.boards
    cel = app.ctx.celebrations

    def step(board, data, expect):
        STATE["prem" if board is prem else "epl"] = data
        app.ctx.http._cache.clear()
        board.check_favourites()
        got = [(e.kind, e.what, e.tag) for e in cel.queue]
        cel.queue.clear()
        ok = [g[:2] for g in got] == expect
        print("%-4s %-40s %s" % ("ok" if ok else "FAIL", got, "" if ok else "expected %s" % expect))
        return ok

    try_play = {"type": {"text": "Try"}, "clock": {"displayValue": "52'"}, "team": {"id": "25907"}, "scoringPlay": True}
    drop = {"type": {"text": "Drop Goal"}, "clock": {"displayValue": "70'"}, "team": {"id": "25907"}, "scoringPlay": True}
    goal = {"type": {"text": "Goal"}, "clock": {"displayValue": "67'"}, "team": {"id": "360"}, "scoringPlay": True,
            "athletesInvolved": [{"displayName": "Bruno Fernandes"}]}
    results = [
        step(prem, rugby("0", "0", "pre"), []),
        step(prem, rugby("0", "0", "in"), []),
        step(prem, rugby("7", "0", "in", [try_play]), [("score", "TRY+CONV")]),
        step(prem, rugby("7", "0", "in", [try_play]), []),               # no repeat
        step(prem, rugby("7", "5", "in", [try_play]), [("conceded", "TRY")]),
        step(prem, rugby("10", "5", "in"), [("score", "PENALTY")]),
        step(prem, rugby("0", "0", "in"), []),                           # ESPN glitch
        step(prem, rugby("10", "5", "in"), []),                          # ...and back: no repeat
        step(prem, rugby("13", "5", "in", [try_play, drop]), [("score", "DROP GOAL")]),
        step(prem, rugby("13", "5", "post"), [("win", "WIN")]),
        step(epl, soccer("0", "0", "in"), []),
        step(epl, soccer("1", "0", "in", [goal]), [("score", "GOAL")]),
        step(epl, soccer("1", "1", "in"), [("conceded", "GOAL")]),
        step(epl, soccer("1", "1", "post"), []),                         # draw: nothing
    ]
    print("detection: %d/%d passed" % (sum(results), len(results)))

    # countdown: United at Chelsea in 4 days, then on match day
    STATE["days"] = {"20261028": soccer("", "", "pre")}
    ev = STATE["days"]["20261028"]["events"][0]
    ev["date"] = ev["competitions"][0]["date"] = "2026-10-28T20:00Z"
    app.ctx.http._cache.clear()
    sc = cd.safe_scenes()
    led(next(iter(sc[0].frames(128, 32)))[0]).save(os.path.join(out, "countdown_days.png"))
    app.ctx.clock.freeze(datetime(2026, 10, 28, 17, 45, 24, tzinfo=ZoneInfo("Europe/London")))
    app.ctx.http._cache.clear()
    sc = cd.safe_scenes()
    led(next(iter(sc[0].frames(128, 32)))[0]).save(os.path.join(out, "countdown_matchday.png"))
    print("countdown scenes:", [type(s).__name__ for s in sc])

    runs = [(n, "Northampton Saints") for n in cel.test_names() if n.startswith("rugby_")]
    runs += [(n, "Manchester United") for n in cel.test_names() if n.startswith("soccer_")]
    runs += [("rugby_try", "Leicester Tigers"), ("soccer_goal", "Arsenal"), ("soccer_win", "")]
    for name, team in runs:
        cel.test(name, team)
        name = "%s_%s" % (name, (team or "any").split()[0].lower())
        (scene,) = cel.pop_scenes()
        n, gen = save_gif(scene, os.path.join(out, name + ".gif"))
        print("%-24s %3d frames  %.2fs (%.1f ms/frame)" % (name, n, n * 0.05, gen * 1000 / max(1, n)))


if __name__ == "__main__":
    main()
