#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Offline check of Six Nations mode and the season window (made-up results).

    python3 tests/sixnations_demo.py out_dir
"""
import os
import sys
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

import demo  # noqa: E402
import matchday_demo as md  # noqa: E402
from redesign_demo import FakeTime  # noqa: E402
from scoreboard.app import App  # noqa: E402

CONFIG = """
timezone: Europe/London
display: {rows: 32, cols: 128, chainLength: 1}
dataDir: %s
sportsDefaults: {layout: pinned, scrollPause: "2.5s"}
# the demos show every board every time round (the calmer rotation is measured by rotation_time.py)
rotation: {weatherWhenItMatters: false, newsEvery: 1, tablesEvery: 1, fplWeekends: false, stocksMarketHours: false, reportTimes: 0, fplLeaguesTakeTurns: false}
boards:
  - {type: league, league: sixnations, advanceDays: 7, standings: {enabled: true}, headlines: {enabled: false}}
"""

NATIONS = {"ENG": ("1", "England", "ffffff"), "SCO": ("2", "Scotland", "1f3fbf"), "IRE": ("3", "Ireland", "1d9a4a"),
           "WAL": ("4", "Wales", "e8202e"), "FRA": ("9", "France", "2047ff"), "ITA": ("20", "Italy", "5fb4ff")}
# made-up fixtures and scores for the demo: (ESPN day, kick-off UTC, home, away, home score, away score)
FIXTURES = [("20260205", "20:10", "FRA", "IRE", 36, 14), ("20260207", "14:10", "ITA", "SCO", 18, 24),
            ("20260207", "16:40", "ENG", "WAL", 30, 10), ("20260214", "14:10", "IRE", "ITA", 40, 12),
            ("20260214", "16:40", "SCO", "ENG", 20, 17), ("20260215", "15:10", "WAL", "FRA", 15, 32),
            ("20260221", "14:10", "ENG", "IRE", 22, 19), ("20260221", "16:40", "WAL", "SCO", 21, 23),
            ("20260222", "15:10", "FRA", "ITA", 45, 10), ("20260306", "20:10", "IRE", "WAL", 33, 13),
            ("20260307", "14:10", "SCO", "FRA", 16, 27), ("20260307", "16:40", "ITA", "ENG", 14, 38),
            ("20260314", "14:10", "IRE", "SCO", 43, 21), ("20260314", "16:40", "WAL", "ITA", 31, 17),
            ("20260314", "20:10", "FRA", "ENG", 48, 30)]
NOW = {"t": None}


def team(abbr, home, score):
    tid, name, col = NATIONS[abbr]
    return {"id": tid, "homeAway": "home" if home else "away", "score": score,
            "team": {"id": tid, "abbreviation": abbr, "displayName": name, "shortDisplayName": name, "color": col,
                     "logo": "https://a.espncdn.com/i/teamlogos/rugby/teams/500/%s.png" % tid}}


def day_events(day):
    out = []
    for d, ko, h, a, hs, as_ in FIXTURES:
        if d != day:
            continue
        date = "%s-%s-%sT%sZ" % (d[:4], d[4:6], d[6:], ko)
        start = datetime.strptime(date, "%Y-%m-%dT%H:%MZ")
        done = NOW["t"] and start < NOW["t"]
        st = "post" if done else "pre"
        out.append({"id": d + h, "date": date, "competitions": [{"date": date, "competitors": [
            team(h, True, str(hs) if done else ""), team(a, False, str(as_) if done else "")],
            "status": {"type": {"state": st, "completed": done, "shortDetail": "FT" if done else ""}}}]})
    return out


def standings():
    done = [f for f in FIXTURES if NOW["t"] and datetime.strptime(f[0] + f[1], "%Y%m%d%H:%M") < NOW["t"]]
    tab = {k: {"P": 0, "W": 0, "D": 0, "L": 0, "PD": 0, "BP": 0, "PTS": 0} for k in NATIONS}
    for _, _, h, a, hs, as_ in done:
        for me, ms, ts in ((h, hs, as_), (a, as_, hs)):
            r = tab[me]
            r["P"] += 1
            r["PD"] += ms - ts
            if ms > ts:
                r["W"] += 1
                r["PTS"] += 4
            elif ms < ts:
                r["L"] += 1
                if ts - ms <= 7:
                    r["BP"] += 1
                    r["PTS"] += 1
            if ms >= 30:                  # stand-in for the 4-try bonus in this made-up data
                r["BP"] += 1
                r["PTS"] += 1
    order = sorted(tab, key=lambda k: (-tab[k]["PTS"], -tab[k]["PD"]))
    entries = []
    for i, k in enumerate(order):
        r = tab[k]
        tid, name, _ = NATIONS[k]
        stats = [("rank", i + 1), ("gamesPlayed", r["P"]), ("gamesWon", r["W"]), ("gamesDrawn", r["D"]),
                 ("gamesLost", r["L"]), ("pointsDifference", r["PD"]), ("bonusPoints", r["BP"]), ("points", r["PTS"])]
        entries.append({"team": {"id": tid, "abbreviation": k, "shortDisplayName": name, "displayName": name},
                        "stats": [{"name": n, "value": v, "displayValue": str(v)} for n, v in stats]})
    return {"children": [{"name": "Six Nations", "standings": {"entries": entries}}]}


CALENDAR = ["2026-%s-%sT08:00Z" % (d[4:6], d[6:]) for d in sorted({f[0] for f in FIXTURES})]


def override(key):
    if "180659/standings" in key:
        return standings()
    if "180659/scoreboard" in key:
        lg = {"name": "Six Nations", "calendar": CALENDAR,
              "season": {"year": 2026, "startDate": "2026-01-31T05:00Z", "endDate": "2026-03-17T03:59Z"}}
        if "dates=" in key:
            return {"leagues": [lg], "events": day_events(key.split("dates=")[1][:8])}
        return {"leagues": [lg], "events": day_events("20260314")}
    if "/teamlogos/" in key:
        return demo.png(demo.fake_logo("25898"))
    return demo.override(key)


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "out_sixnations")
    os.makedirs(out, exist_ok=True)
    cfg = os.path.join(out, "_cfg.yaml")
    with open(cfg, "w") as f:
        f.write(CONFIG % os.path.join(out, "_data"))
    import scoreboard.scenes as scn
    scn.time = FakeTime
    from zoneinfo import ZoneInfo
    tz = ZoneInfo("Europe/London")
    W, H = 128, 32
    for when in [(2026, 10, 16), (2027, 1, 20), (2027, 1, 22), (2026, 2, 23), (2026, 3, 18), (2026, 3, 25)]:
        app = App(cfg, preview=True)
        app.ctx.http.override = override
        now = datetime(*when, 12, 0, tzinfo=tz)
        app.ctx.clock.freeze(now)
        NOW["t"] = now.replace(tzinfo=None)
        b = app.boards[0]
        on = b.active()
        print(now.date(), "showing" if on else "hidden", b.season.span()[:2], b.season.phase())
        if on:
            frames, firsts = md.play(b.safe_scenes(), W, H)
            md.save(frames, out, "six_%s" % now.date(), md.keys(firsts, len(frames), 0))


if __name__ == "__main__":
    main()
