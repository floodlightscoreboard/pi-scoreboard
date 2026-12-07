#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Offline check of the match-day package: the pre-match show, the live card
with sin-bin timers, the full-time hand-back and the scoring replay banners.

    python3 tests/matchday_demo.py out_dir
"""
import os
import sys
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

import demo  # noqa: E402
import metno_fixture  # noqa: E402
import live_demo  # noqa: E402
from redesign_demo import FakeTime, led  # noqa: E402
from scoreboard.app import App  # noqa: E402

demo.TEAMS.update({"360": ("MUN", "Manchester United", "da291c")})

CONFIG = """
timezone: Europe/London
display: {rows: 32, cols: 128, chainLength: 1}
dataDir: %s
fontSet: brochure
sportsDefaults:
  layout: pinned
  favoriteTeams: [Northampton Saints, Manchester United]
  favoriteSticky: true
  previousDays: 1
  advanceDays: 3
# the demos show every board every time round (the calmer rotation is measured by rotation_time.py)
rotation: {weatherWhenItMatters: false, newsEvery: 1, tablesEvery: 1, fplWeekends: false, stocksMarketHours: false, reportTimes: 0, fplLeaguesTakeTurns: false}
boards:
  - {type: clock, style: nextUp}
  - {type: countdown, team: Northampton Saints, leagues: [prem], style: crests}
  - {type: league, league: prem, standings: {enabled: true}}
matchDetail: {tv: {prem: TNT SPORTS}}
matchDay: {enabled: true}
"""


def ev(text, secs, team, name, period):
    return {"type": {"text": text}, "clock": {"value": secs, "displayValue": "%d'" % (secs // 60 + 1)},
            "period": {"number": period}, "team": {"id": team},
            "participants": [{"athlete": {"displayName": name}}]}


def recent(team, rows):
    return {"team": {"id": team}, "events": [
        {"gameDate": d, "score": s, "gameResult": r, "atVs": a, "opponent": {"displayName": o, "abbreviation": o[:3]},
         "leagueAbbreviation": "PREM"} for d, s, r, a, o in rows]}


PLAYS = [ev("try", 380, "25907", "Alex Mitchell", 1), ev("conversion", 430, "25907", "Fin Smith", 1),
         ev("try", 1150, "25898", "Cameron Redpath", 1), ev("red card", 1850, "25898", "Will Stuart", 1),
         ev("penalty goal", 2100, "25907", "Fin Smith", 1), ev("try", 2560, "25907", "Tommy Freeman", 2),
         ev("yellow card", 2700, "25898", "Ted Hill", 2), ev("yellow card", 2905, "25907", "Henry Pollock", 2)]

SUMMARY = {
    "header": {"competitions": [{"details": PLAYS}]},
    "gameInfo": {"venue": {"fullName": "cinch Stadium at Franklin's Gardens", "shortName": "Northampton",
                           "address": {"city": "Northampton", "state": "England"}}},
    "lastFiveGames": [
        recent("25907", [("2026-10-24T10:00Z", "33-17", "W", "vs", "Exeter Chiefs"),
                         ("2026-10-17T14:00Z", "24-27", "L", "@", "Saracens"),
                         ("2026-10-10T14:05Z", "41-12", "W", "vs", "Sale Sharks"),
                         ("2026-10-03T14:00Z", "30-30", "D", "@", "Bristol Bears"),
                         ("2026-09-26T14:00Z", "38-21", "W", "vs", "Newcastle Red Bulls")]),
        recent("25898", [("2026-10-24T14:00Z", "27-24", "W", "vs", "Leicester Tigers"),
                         ("2026-10-17T14:00Z", "35-10", "W", "vs", "Gloucester"),
                         ("2026-10-10T14:05Z", "48-71", "L", "@", "Northampton Saints"),
                         ("2026-10-03T14:00Z", "29-19", "W", "vs", "Harlequins"),
                         ("2026-09-26T14:00Z", "31-14", "W", "@", "Sale Sharks")])],
    "headToHeadGames": [
        {"team": {"id": "25907"}, "events": [
            {"gameDate": d, "score": s, "gameResult": r, "atVs": a, "homeTeamId": h, "awayTeamId": w,
             "homeTeamScore": hs, "awayTeamScore": as_, "opponent": {"displayName": "Bath Rugby"}}
            for d, s, r, a, h, w, hs, as_ in [
                ("2026-10-10T14:05Z", "71-48", "W", "vs", "25907", "25898", "71", "48"),
                ("2026-05-31T14:00Z", "21-23", "L", "@", "25898", "25907", "23", "21"),
                ("2026-01-03T15:00Z", "29-24", "W", "vs", "25907", "25898", "29", "24"),
                ("2025-06-14T15:00Z", "21-23", "L", "vs", "25898", "25907", "23", "21"),
                ("2025-03-22T15:00Z", "31-26", "W", "@", "25898", "25907", "26", "31")]]}],
    "rosters": [live_demo.roster("25907", live_demo.SAINTS, rugby=True)],
}

STATE = {"prem": None}


def override(key):
    if "nominatim.openstreetmap.org" in key:
        return metno_fixture.PLACE
    if "api.met.no" in key:
        return metno_fixture.matchday_weather()
    if "/rugby/267979/summary" in key:
        return SUMMARY
    if "/rugby/267979/scoreboard" in key:
        return STATE["prem"]
    if "/scoreboard" in key:
        return {"events": []}
    return demo.override(key)


def game(state, hs="", as_="", short="", clock="", secs=None, period=0):
    e = demo.event("5", "2026-10-27T15:00Z", "25907", "25898", hs, as_, state, short, clock)
    st = e["competitions"][0]["status"]
    st["period"] = period
    if secs is not None:
        st["clock"] = secs
    e["competitions"][0]["details"] = PLAYS if state != "pre" else []
    return {"leagues": demo.PREM["leagues"], "events": [e]}


def save(frames, out, tag, keys=()):
    gif, durs, acc = [], [], 0.0
    for img, d in frames:
        if d >= 0.2 or acc >= 0.06 or not gif:
            gif.append(led(img, 3))
            durs.append(min(4000, max(20, int((d + acc) * 1000))))
            acc = 0.0
        else:
            acc += d
    gif[0].save(os.path.join(out, tag + ".gif"), save_all=True, append_images=gif[1:], duration=durs, loop=0)
    for i, k in enumerate(keys):
        led(frames[min(k, len(frames) - 1)][0], 4).save(os.path.join(out, "%s_k%d.png" % (tag, i)))
    print(tag, len(frames), "frames", "%.1fs" % sum(d for _, d in frames))


def keys(firsts, total, skip=2):
    ends = firsts[1:] + [total]
    return [min(f + skip, e - 1) for f, e in zip(firsts, ends)]


def play(scenes, W, H, cap=2500):
    frames, firsts = [], []
    for sc in scenes:
        firsts.append(len(frames))
        n = 0
        for img, d in sc.frames(W, H):
            frames.append((img.copy(), d))
            FakeTime.t += d
            n += 1
            if n > cap:
                break
    return frames, firsts


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "out_matchday")
    os.makedirs(out, exist_ok=True)
    data = os.path.join(out, "_data")
    import shutil
    shutil.rmtree(data, ignore_errors=True)
    cfg = os.path.join(out, "_cfg.yaml")
    with open(cfg, "w") as f:
        f.write(CONFIG % data)
    import scoreboard.matchday as mdmod
    import scoreboard.scenes as scn
    import scoreboard.celebrate as cel
    scn.time = mdmod.time = cel.time = FakeTime
    app = App(cfg, preview=True)
    app.ctx.http.override = override
    from zoneinfo import ZoneInfo
    tz = ZoneInfo("Europe/London")
    W, H = app.display.width, app.display.height
    md = app.ctx.matchday
    from scoreboard import premium
    PACK = premium.installed()          # the match-day show, banners and full celebrations are premium

    # 1. before kick-off
    if PACK:  # (premium: the match-day show)
        STATE["prem"] = game("pre")
        app.ctx.clock.freeze(datetime(2026, 10, 27, 13, 45, 24, tzinfo=tz))
        phase, fx = md.current(0)
        print("phase:", phase)
        frames, firsts = play(md.scenes(phase, fx), W, H)
        save(frames, out, "1_prematch", keys(firsts, len(frames), 40))

    # 2. live: two in the bin, one red card
    STATE["prem"] = game("in", "24", "17", "49'", "49'", 2925, 2)
    app.ctx.clock.freeze(datetime(2026, 10, 27, 15, 58, tzinfo=tz))
    app.ctx.http._cache.clear()
    md._cache = (-1e9, None)
    league = next(b for b in app.boards if b.kind == "league")
    frames, firsts = play(league.sticky_scenes()[:1], W, H)
    save(frames, out, "2_live", [0, 8])

    # 3. after the final whistle
    if PACK:  # (premium: the full-time show)
        STATE["prem"] = game("post", "31", "24", "FT", "", None, 2)
        app.ctx.clock.freeze(datetime(2026, 10, 27, 16, 58, tzinfo=tz))
        app.ctx.http._cache.clear()
        md._cache = (-1e9, None)
        phase, fx = md.current(0)
        print("phase:", phase)
        frames, firsts = play(md.scenes(phase, fx), W, H)
        save(frames, out, "3_fulltime", keys(firsts, len(frames), 2))

    # 4. replay banners after the celebrations
    if PACK:  # (premium: the full celebrations and banners)
        c = app.ctx.celebrations
        for name in ("saints_try", "saints_missed_conversion", "united_goal", "saints_conceded"):
            c.queue.clear()
            c.test(name)
            evt = c.queue[0]
            frames, _ = play([c.artist.scene(evt)], W, H)
            # key frame: the banner once the name has slid in
            save(frames, out, "4_" + name, [len(frames) - 45, len(frames) - 10])


if __name__ == "__main__":
    main()
