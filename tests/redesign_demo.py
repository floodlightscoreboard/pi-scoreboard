#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Offline check of the redesigned boards: renders each board's scenes to
animated GIFs (4x size, LED dots) plus a contact sheet of key frames.

    python3 tests/redesign_demo.py out_dir
"""
import os
import sys
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)

from PIL import Image, ImageDraw  # noqa: E402

import demo  # noqa: E402
import fpl_demo  # noqa: E402
from scoreboard.app import App  # noqa: E402

CONFIG = """
timezone: Europe/London
display: {rows: 32, cols: 128, chainLength: 1}
dataDir: %s
sportsDefaults:
  layout: pinned
  scrollMode: true
  scrollPause: "2.5s"
  showRecord: true
  favoriteTeams: [NOR]
  previousDays: 1
  advanceDays: 3
  headlines: {enabled: true, max: 2}
# the demos show every board every time round (the calmer rotation is measured by rotation_time.py)
rotation: {weatherWhenItMatters: false, newsEvery: 1, tablesEvery: 1, fplWeekends: false, stocksMarketHours: false, reportTimes: 0, fplLeaguesTakeTurns: false}
boards:
  - {type: clock, style: nextUp}
  - {type: fixtures}
  - type: league
    league: prem
    standings: {enabled: true}
  - {type: league, league: epl, headlines: {enabled: false}}
  - {type: countdown, team: NOR, leagues: [prem], lookAheadDays: 14, style: crests}
  - {type: leaderboard, league: pga, layout: table}
  - {type: leaderboard, league: f1, layout: tower}
  - {type: weather, latitude: 51.4, longitude: -2.3, label: "HOME", currentStyle: big, dailyForecast: true, dailyNumber: 2}
  - {type: stocks, symbols: [S&P500, NASDAQ, DOW], layout: cards}
  - {type: text, text: "Welcome to|the Clubhouse", style: static, textColor: {red: 0, green: 172, blue: 240}}
  - {type: spotify, layout: art}
  - {type: fpl, teamId: 7777777, layout: split}
"""


# a Saints fixture three days ahead for the countdown / next-up clock
demo.PREM["events"].append(demo.event("5", "2026-10-27T15:00Z", "25907", "25898", "", "", "pre", "Tue"))
demo.PREM["events"].append(demo.event("6", "2026-10-24T10:00Z", "25907", "116227", "33", "17", "post", "FT"))
demo.PREM["events"].append(demo.event("7", "2026-10-31T14:00Z", "25901", "25907", "", "", "pre", "Sat"))
demo.PREM["events"][-2]["competitions"][0]["details"] = [
    {"type": {"text": "Try"}, "team": {"id": "25907"}, "clock": {"displayValue": "%d'" % m},
     "athletesInvolved": [{"displayName": n}]} for m, n in ((6, "Alex Mitchell"), (22, "George Furbank"),
                                                             (51, "Tommy Freeman"), (77, "Ollie Sleightholme"))]


demo.F1["events"][0]["competitions"][0]["competitors"] = [
    {"order": i + 1, "athlete": {"shortName": n, "abbreviation": a}, "vehicle": {"manufacturer": t},
     "behind": g} for i, (n, a, t, g) in enumerate([
        ("L. Norris", "NOR", "McLaren", ""), ("O. Piastri", "PIA", "McLaren", "+1.8"),
        ("M. Verstappen", "VER", "Red Bull", "+4.2"), ("C. Leclerc", "LEC", "Ferrari", "+9.7"),
        ("G. Russell", "RUS", "Mercedes", "+12.1"), ("L. Hamilton", "HAM", "Ferrari", "+15.0")])]
demo.F1["events"][0]["name"] = "Pirelli United States Grand Prix"
demo.F1["events"][0]["competitions"][0]["venue"] = {"fullName": "Circuit of the Americas"}
for i, c in enumerate(demo.PGA["events"][0]["competitions"][0]["competitors"]):
    c["status"]["thru"] = ["F", "16", "F", "14"][i]


class FakeTime:
    """Drive Live scenes with simulated time so the demo runs instantly. The Spotify
    board's progress line reads it too, so its pictures don't depend on the time of
    day (audit P0.5: a golden check that is green at any hour)."""
    t = 0.0

    @classmethod
    def monotonic(cls):
        return cls.t

    @staticmethod
    def time():
        import time as _t
        return _t.time()


def override(key):
    try:
        return demo.override(key)
    except IOError:
        return fpl_demo.override(key)


def led(img, k=4):
    big = img.convert("RGB").resize((img.width * k, img.height * k), 0)
    m = Image.new("L", big.size, 0)
    d = ImageDraw.Draw(m)
    for y in range(img.height):
        for x in range(img.width):
            d.ellipse([x * k, y * k, x * k + k - 2, y * k + k - 2], fill=255)
    out = Image.new("RGB", big.size, (8, 8, 10))
    out.paste(big, (0, 0), m)
    return out


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "out_redesign")
    only = sys.argv[2:] 
    os.makedirs(out, exist_ok=True)
    data = os.path.join(out, "_data")
    import shutil
    shutil.rmtree(data, ignore_errors=True)
    cfg = os.path.join(out, "_cfg.yaml")
    with open(cfg, "w") as f:
        f.write(CONFIG % data)
    import scoreboard.scenes as scn
    import scoreboard.boards.spotify as spot
    import scoreboard.others as others
    scn.time = FakeTime
    spot.time = FakeTime            # the progress line: the classic card here, Floodlight in others.py
    others.time = FakeTime
    app = App(cfg, preview=True)
    app.ctx.http.override = override
    from zoneinfo import ZoneInfo
    app.ctx.clock.freeze(datetime(2026, 10, 24, 12, 40, tzinfo=ZoneInfo("Europe/London")))
    W, H = app.display.width, app.display.height
    sheet = []
    boards = list(app.boards)
    for b in boards:
        if b.kind == "spotify":   # pretend a track is playing
            b.now_playing = lambda: {"title": "Somebody Told Me", "artist": "The Killers", "art": "",
                                     "progress": 40.0, "length": 197.0, "at": FakeTime.t}
    if os.environ.get("MATCHDAY"):
        app.ctx.clock.freeze(datetime(2026, 10, 27, 13, 45, 24, tzinfo=ZoneInfo("Europe/London")))
    for bi, b in enumerate(boards):
        tag = "%02d_%s" % (bi + 1, b.kind)
        if only and not any(o in tag for o in only):
            continue
        b.prefetch()
        frames = []
        firsts = []
        for sc in b.safe_scenes():
            firsts.append(len(frames))
            n = 0
            for img, d in sc.frames(W, H):
                frames.append((img.copy(), d))
                FakeTime.t += d
                n += 1
                if n > 1500:
                    break
        if not frames:
            print(tag, "no frames")
            continue
        # gif: sample long scrolls so files stay small
        gif, durs, acc = [], [], 0.0
        for img, d in frames:
            if d >= 0.2 or acc >= 0.06 or not gif:
                gif.append(led(img, 3))
                durs.append(min(4000, max(20, int((d + acc) * 1000))))
                acc = 0.0
            else:
                acc += d
        gif[0].save(os.path.join(out, tag + ".gif"), save_all=True, append_images=gif[1:],
                     duration=durs, loop=0)
        pick = sorted(set(firsts[:4] + [i for i, (_, d) in enumerate(frames) if d >= 1.0][:6]))
        if len(pick) < 2:
            pick += [len(frames) // 3, 2 * len(frames) // 3]
        holds = [frames[i][0] for i in pick if i < len(frames)]
        for i, img in enumerate(holds):
            sheet.append((tag, img))
            led(img, 4).save(os.path.join(out, "%s_k%d.png" % (tag, i)))
        print(tag, len(frames), "frames", "%.1fs" % sum(d for _, d in frames))
    rows = [led(img, 4) for _, img in sheet]
    if rows:
        S = Image.new("RGB", (rows[0].width, sum(r.height + 6 for r in rows)), (40, 40, 40))
        y = 0
        for r in rows:
            S.paste(r, (0, y))
            y += r.height + 6
        S.save(os.path.join(out, "sheet.png"))


if __name__ == "__main__":
    main()
