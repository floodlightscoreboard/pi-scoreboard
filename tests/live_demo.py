#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Offline check of live-game mode, the match ticker and line-ups.

    python3 tests/live_demo.py out_dir
"""
import os
import sys
import threading
import time
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

import demo  # noqa: E402
from scoreboard.app import App  # noqa: E402
from scoreboard.scenes import HScroll  # noqa: E402

demo.TEAMS.update({"360": ("MUN", "Manchester United", "da291c"), "1068": ("ATM", "Atletico Madrid", "cb3524")})


def key_event(text, clock, team, name, **kw):
    d = {"type": {"text": text}, "clock": {"displayValue": clock}, "team": {"id": team},
         "participants": [{"athlete": {"displayName": name}}]}
    d.update(kw)
    return d


def roster(team, names, formation="", rugby=False):
    out = []
    for i, n in enumerate(names):
        out.append({"starter": (not rugby) and i < 11, "jersey": str(i + 1), "captain": i == 7,
                    "athlete": {"displayName": n, "lastName": n.split()[-1]}})
    return {"team": {"id": team}, "formation": formation, "roster": out}


UTD = ["Andre Onana", "Diogo Dalot", "Harry Maguire", "Lisandro Martinez", "Luke Shaw", "Kobbie Mainoo",
       "Manuel Ugarte", "Bruno Fernandes", "Amad Diallo", "Bryan Mbeumo", "Matheus Cunha", "Altay Bayindir", "Mason Mount"]
ATM = ["Jan Oblak", "Marcos Llorente", "Robin Le Normand", "Jose Gimenez", "Javi Galan", "Koke", "Rodrigo De Paul",
       "Conor Gallagher", "Antoine Griezmann", "Julian Alvarez", "Giuliano Simeone"]
SAINTS = ["Alex Waller", "Curtis Langdon", "Trevor Davison", "Alex Coles", "Temo Mayanavanua", "Tom Pearson",
          "Henry Pollock", "Sam Graham", "Alex Mitchell", "Fin Smith", "Ollie Sleightholme", "Fraser Dingwall",
          "Rory Hutchinson", "Tommy Freeman", "George Furbank", "Sam Matavesi", "Emmanuel Iyogun", "Elliot Millar Mills",
          "Chunya Munga", "Callum Chick", "Archie McParland", "Anthony Belleau", "James Ramm"]

SUMMARY_UCL = {"header": {"competitions": [{}]}, "broadcasts": [{"media": {"shortName": "Paramount+"}}],
               "keyEvents": [key_event("Kickoff", "0'", "", ""),
                             key_event("Goal", "23'", "360", "Bruno Fernandes", scoringPlay=True),
                             key_event("Yellow Card", "31'", "1068", "Koke"),
                             key_event("Goal - Header", "40'", "1068", "Antoine Griezmann", scoringPlay=True),
                             key_event("Substitution", "60'", "360", "Mason Mount"),
                             key_event("Penalty - Missed", "62'", "1068", "Julian Alvarez"),
                             key_event("Goal", "67'", "360", "Bryan Mbeumo", scoringPlay=True),
                             key_event("Red Card", "80'", "1068", "Jose Gimenez")],
               "rosters": [roster("1068", ATM, "4-4-2"), roster("360", UTD, "3-4-2-1")]}
SUMMARY_PREM = {"header": {"competitions": [{"details": [
    key_event("try", "7'", "25907", "Fin Smith"), key_event("conversion", "8'", "25907", "Fin Smith"),
    key_event("try", "10'", "25898", "Tom Carr-Smith"), key_event("penalty goal", "24'", "25907", "Fin Smith"),
    key_event("yellow card", "31'", "25898", "Ted Hill"), key_event("drop goal", "39'", "25907", "Fin Smith")]}]},
    "rosters": [roster("25907", SAINTS, rugby=True)]}

LIVE = {"prem": None, "ucl": None, "epl": None}


def save_lineups(sc, path):
    """The line-up strip (Classic), or every line-up page stacked (Floodlight)."""
    if len(sc) < 2:
        return
    if isinstance(sc[1], HScroll):
        sc[1].strip.resize((sc[1].strip.width * 3, 96), 0).save(path)
        return
    from PIL import Image
    pages = [next(iter(s.frames(128, 32)))[0] for s in sc[1:]]
    sheet = Image.new("RGB", (512, 130 * len(pages)))
    for i, p in enumerate(pages):
        sheet.paste(p.resize((512, 128), 0), (0, i * 130))
    sheet.save(path)


def override(key):
    if "summary" in key:
        return SUMMARY_UCL if "uefa.champions" in key else SUMMARY_PREM
    if "/rugby/267979/scoreboard" in key:
        return LIVE["prem"]
    if "/soccer/uefa.champions/scoreboard" in key:
        return LIVE["ucl"]
    if "/soccer/eng.1/scoreboard" in key:
        return LIVE["epl"]
    if "/scoreboard" in key:
        return {"events": []}
    return demo.override(key)


CONFIG = """
timezone: Europe/London
display: {rows: 32, cols: 128}
dataDir: %s
sportsDefaults:
  favoriteTeams: [Northampton Saints, Manchester United]
  favoriteSticky: true
  stickyDelay: "%s"
  stickyBreak: live
  previousDays: 0
  advanceDays: 0
  scrollDelay: "2ms"
  boardDelay: "1s"
  headlines: {enabled: false}
matchDetail:
  enabled: true
  tickerDelay: "2ms"
  tv: {ucl: TNT SPORTS, prem: TNT SPORTS}
# the demos show every board every time round (the calmer rotation is measured by rotation_time.py)
rotation: {weatherWhenItMatters: false, newsEvery: 1, tablesEvery: 1, fplWeekends: false, stocksMarketHours: false, reportTimes: 0, fplLeaguesTakeTurns: false}
boards:
  - {type: clock, boardDelay: "1s"}
  - {type: league, league: prem}
  - {type: league, league: ucl}
  - {type: league, league: epl}
  - {type: text, text: "Welcome", boardDelay: "1s"}
"""


def _ticker(board):
    """The match ticker among a live game's scenes (the Director may add a split card) - with the
    events set to scroll, as the ticker is now a choice (P1.1)."""
    md = board.ctx.match_detail
    keep, md.feed = md.feed, "scroll"
    try:
        return next(sc for sc in board.sticky_scenes() if hasattr(sc, "strip"))
    finally:
        md.feed = keep


def _feed(board, out, name):
    """The match feed (P1.1, Floodlight's default): the still page after the live card."""
    from scoreboard import design
    from scoreboard.scenes import Static
    if not design.floodlight():
        return
    pages = [sc for sc in board.sticky_scenes() if isinstance(sc, Static)]
    if pages:
        img = pages[-1].img if hasattr(pages[-1], "img") else next(iter(pages[-1].frames(128, 32)))[0]
        img.convert("RGB").resize((img.width * 4, img.height * 4), 0).save(os.path.join(out, name + ".png"))


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "out_live")
    os.makedirs(out, exist_ok=True)
    import shutil
    shutil.rmtree(os.path.join(out, "_d"), ignore_errors=True)
    cfg = os.path.join(out, "_c.yaml")
    open(cfg, "w").write(CONFIG % (os.path.join(out, "_d"), "4s"))
    app = App(cfg, preview=True)
    app.ctx.http.override = override
    app.ctx.celebrations.enabled = False
    from zoneinfo import ZoneInfo
    app.ctx.clock.freeze(datetime(2026, 10, 24, 15, 40, tzinfo=ZoneInfo("Europe/London")))
    prem, ucl, epl = app.boards[1:4]

    # 1. United live at Atletico, two other EPL games live, Saints not playing
    ucl_ev = demo.event("777", "2026-10-24T14:00Z", "1068", "360", "1", "2", "in", "81'", "81'", sport="soccer")
    LIVE["ucl"] = {"leagues": [{"name": "UCL"}], "events": [ucl_ev]}
    LIVE["epl"] = demo.EPL
    LIVE["prem"] = {"events": []}

    for name, img in [("ticker_united", _ticker(ucl).strip)]:
        img.resize((img.width * 3, img.height * 3), 0).save(os.path.join(out, name + ".png"))
    _feed(ucl, out, "feed_united")
    print("united sticky scenes:", [type(s).__name__ for s in ucl.sticky_scenes()])

    # Saints rugby ticker
    LIVE["prem"] = {"leagues": [{"name": "Prem"}], "events": [
        demo.event("901", "2026-10-24T14:00Z", "25907", "25898", "18", "5", "in", "41'", "41'")]}
    s = _ticker(prem)
    s.strip.resize((s.strip.width * 3, 96), 0).save(os.path.join(out, "ticker_saints.png"))
    _feed(prem, out, "feed_saints")
    LIVE["prem"] = {"events": []}

    # line-ups on the countdown board on match day
    from scoreboard.boards.countdown import CountdownBoard
    LIVE["ucl"] = {"leagues": [{"name": "UCL"}], "events": [
        demo.event("777", "2026-10-24T19:00Z", "1068", "360", "", "", "pre", "", "", sport="soccer")]}
    app.ctx.http._cache.clear()
    cd = CountdownBoard({"type": "countdown", "team": "Manchester United", "leagues": ["ucl"]}, app.ctx)
    sc = cd.safe_scenes()
    print("countdown scenes:", [type(x).__name__ for x in sc])
    first = next(iter(sc[0].frames(128, 32)))[0]
    first.resize((512, 128), 0).save(os.path.join(out, "countdown_tv.png"))
    save_lineups(sc, os.path.join(out, "lineups_united.png"))
    rugby_cd = CountdownBoard({"type": "countdown", "team": "Northampton Saints", "leagues": ["prem"]}, app.ctx)
    LIVE["prem"] = {"leagues": [{"name": "Prem"}], "events": [
        demo.event("901", "2026-10-24T19:00Z", "25907", "25898", "", "", "pre", "", "")]}
    app.ctx.http._cache.clear()
    sc = rugby_cd.safe_scenes()
    save_lineups(sc, os.path.join(out, "lineups_saints.png"))
    print("saints countdown scenes:", [type(x).__name__ for x in sc])

    # 2. the main loop: United live -> 4s on the game -> other live scores -> back
    LIVE["prem"] = {"events": []}
    LIVE["ucl"] = {"leagues": [{"name": "UCL"}], "events": [ucl_ev]}
    app.ctx.http._cache.clear()
    log = []
    orig = app.display.show

    def show(img):
        if not log or log[-1][1] != app.current:
            log.append((round(time.monotonic() - t0, 1), app.current))
        orig(img)
    app.display.show = show
    t0 = time.monotonic()
    th = threading.Thread(target=app.run_forever, daemon=True)
    th.start()
    time.sleep(14)
    # full time: back to the normal rotation
    ucl_ev["competitions"][0]["status"]["type"].update({"state": "post", "completed": True, "shortDetail": "FT"})
    app.ctx.http._cache.clear()
    time.sleep(10)
    app.stopping = True
    app.wake.set()
    for t, cur in log:
        print("%5.1fs  %s" % (t, cur))


if __name__ == "__main__":
    main()
