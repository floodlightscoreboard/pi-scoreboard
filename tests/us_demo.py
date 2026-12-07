#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
# Copyright (C) 2026 The Pi Floodlight Scoreboard authors
"""Offline demo of the US live cards (us-sports-design.md) with made-up games: the NFL on a drive,
in the red zone and between drives, the NBA with a run and in overtime, and What it means after a
Heat win with the conference place. At 128x32 the live card; at 64x32 (size_demo.py) the compact
card; at 128x64 the full-height card with the line score.

    python3 tests/us_demo.py out_dir
"""
import os
import sys
from datetime import datetime, timezone
from types import SimpleNamespace as NS

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)

from scoreboard import cards, compact, design, uscards  # noqa: E402
from scoreboard.boards.sports import LeagueBoard  # noqa: E402
from scoreboard.espn import Game, Team  # noqa: E402
from scoreboard.leagues import LEAGUES  # noqa: E402

CONFIG = """
timezone: Europe/London
display: {rows: 32, cols: 128, chainLength: 1}
"""
NFL, NBA, NHL = LEAGUES["nfl"], LEAGUES["nba"], LEAGUES["nhl"]
# the NHL match pages, as the board holds them (penalties, goals, the shootout)
HELD = {"h1": {"us_hockey": {"penalties": [{"id": "p", "team": "18", "player": "X", "what": "Tripping", "minutes": 2,
                                            "ptype": "Minor", "period": 2, "clock": "5:00"}], "goals": [], "shootout": []}},
        "h2": {"us_hockey": {"penalties": [], "shootout": [], "goals": [
            {"id": "g", "team": "16", "player": "Ben Kindel", "period": 3, "clock": "3:28", "strength": "PP",
             "home": 1, "away": 2}]}},
        "h3": {"us_hockey": {"penalties": [], "goals": [], "shootout": [
            {"team": "16", "scored": True}, {"team": "18", "scored": False}, {"team": "16", "scored": False},
            {"team": "18", "scored": True}]}}}


def team(i, abbr, name, short, col, alt, score, periods, record=""):
    return Team(id=i, abbr=abbr, name=name, short_name=short, color=col, alt_color=alt, score=str(score),
                periods=periods, record=record)


def games():
    buf = lambda s, p: team("2", "BUF", "Buffalo Bills", "Bills", "00338d", "c60c30", s, p, "7-1")  # noqa: E731
    mn = lambda s, p: team("16", "MIN", "Minnesota Vikings", "Vikings", "4f2683", "ffc62f", s, p, "6-2")  # noqa: E731
    mia = lambda s, p: team("14", "MIA", "Miami Heat", "Heat", "98002e", "f9a01b", s, p, "18-12")  # noqa: E731
    atl = lambda s, p: team("1", "ATL", "Atlanta Hawks", "Hawks", "c8102e", "fdb927", s, p, "15-15")  # noqa: E731
    sj = lambda s, p: team("18", "SJ", "San Jose Sharks", "Sharks", "006d75", "ea7200", s, p, "8-11-2")  # noqa: E731
    pit = lambda s, p: team("16", "PIT", "Pittsburgh Penguins", "Penguins", "fcb514", "000000", s, p, "7-10-2")  # noqa: E731
    return [
        ("nfl_drive", NFL, Game(id="n1", start=None, state="in", detail="6:11 - 3rd", clock="6:11", period=3,
                               home=mn(13, [0, 10, 3]), away=buf(17, [7, 3, 7]),
                               situation={"shortDownDistanceText": "3rd & 4", "possessionText": "MIN 35",
                                          "possession": "2", "isRedZone": False, "homeTimeouts": 2,
                                          "awayTimeouts": 3})),
        ("nfl_redzone", NFL, Game(id="n2", start=None, state="in", detail="1:48 - 4th", clock="1:48", period=4,
                                 home=mn(20, [0, 10, 3, 7]), away=buf(17, [7, 3, 7, 0]),
                                 situation={"shortDownDistanceText": "1st & Goal", "possessionText": "MIN 6",
                                            "possession": "2", "isRedZone": True, "homeTimeouts": 1,
                                            "awayTimeouts": 2})),
        ("nfl_half", NFL, Game(id="n3", start=None, state="in", detail="Halftime", clock="0:00", period=2,
                              home=mn(10, [0, 10]), away=buf(10, [7, 3]))),
        ("nfl_tvsync", NFL, Game(id="n4", start=None, state="in", detail="9:02 - 2nd", clock="9:02", period=2,
                                home=mn(0, [0, 7]), away=buf(7, [7, 0]))),       # (line score ahead: names)
        ("nba_q4", NBA, Game(id="b1", start=None, state="in", detail="2:31 - 4th", clock="2:31", period=4,
                            home=mia(104, [28, 25, 31, 20]), away=atl(99, [24, 30, 22, 23]))),
        ("nba_ot", NBA, Game(id="b2", start=None, state="in", detail="3:12 - OT", clock="3:12", period=5,
                            home=mia(118, [28, 25, 31, 26, 8]), away=atl(115, [24, 30, 22, 34, 5]))),
        ("nhl_pp", NHL, Game(id="h1", start=None, state="in", detail="14:00 - 2nd", clock="14:00", period=2,
                            home=sj(1, [1, 0]), away=pit(1, [0, 1]))),
        ("nhl_goal", NHL, Game(id="h2", start=None, state="in", detail="10:00 - 3rd", clock="10:00", period=3,
                              home=sj(1, [1, 0, 0]), away=pit(2, [0, 1, 1]))),
        ("nhl_shootout", NHL, Game(id="h3", start=None, state="in", detail="In SO", clock="0:00", period=5,
                                  home=sj(2, [1, 0, 1, 0, 0]), away=pit(2, [0, 1, 1, 0, 0]))),
    ]


def east_standings():
    """ESPN's NBA standings in its shape (conferences, the order in playoffSeed): the Heat 8th in the East."""
    from scoreboard.espn import ESPN

    def e(tid, abbr, w, l, seed):
        return {"team": {"id": tid, "abbreviation": abbr}, "stats": [
            {"name": "wins", "value": w, "displayValue": str(w)}, {"name": "losses", "value": l, "displayValue": str(l)},
            {"name": "playoffSeed", "value": float(seed), "displayValue": str(seed)}]}
    espn = ESPN.__new__(ESPN)
    espn.results = None
    return espn._standings(NBA, {"children": [{"name": "Eastern Conference", "standings": {"entries": [
        e("14", "MIA", 18, 12, 8), e("20", "PHI", 23, 7, 1), e("1", "ATL", 15, 15, 10)]}}]})


class Logos:
    small = "badge"

    def get(self, *a, **k):
        return None


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "out_us")
    os.makedirs(out, exist_ok=True)
    design.set_style(os.environ.get("SCOREBOARD_STYLE") or "floodlight")
    W = int(CONFIG.split("cols: ")[1].split(",")[0])
    H = int(CONFIG.split("rows: ")[1].split(",")[0])
    now = datetime(2026, 11, 16, 20, 0, tzinfo=timezone.utc)
    ctx = NS(espn=NS(summary_held=lambda lg, gid: HELD.get(gid, {}), standings=lambda lg, **k: []), logos=Logos(), tvsync=None,
             recording=None, spoiler=lambda: False, clock=NS(now=lambda: now, local=lambda d: d))
    hook = cards.hourglass
    cards.hourglass = lambda img, ctx, g: None
    n = 0
    try:
        for name, lg, g in games():
            favs = ["Buffalo Bills", "Miami Heat", "San Jose Sharks"]
            if (W, H) == (128, 64) and design.floodlight():
                from scoreboard import tall as _tall
                img = _tall.tall_card(NS(W=128, H=32, ctx=ctx), g, "x", lg, favs, 0.0)
            elif compact.on(W) and H == 32:
                board = NS(lg=lg, favs=favs, width=W, height=H, ctx=ctx, key=lg.espn, hide_fav=False,
                           spoils=lambda g: False, fav_colour=None, _highlight={})
                board._status = lambda g, now, b=board: LeagueBoard._status(b, g, now)
                img = compact.league_game(board, g)
            elif W >= 128 and H == 32 and design.floodlight():
                img = uscards.live_card(NS(W=W, H=H, ctx=ctx), g, "x", lg, favs, 0.0)
            else:
                continue
            img.save(os.path.join(out, "%s.png" % name))
            n += 1
        if (W, H) == (128, 32) and design.floodlight():
            # What it means after a Heat win: the record and division, the conference place, the top scorer
            g = Game(id="b9", start=None, state="post", detail="Final", clock="0.0", period=4,
                     home=Team(id="14", abbr="MIA", name="Miami Heat", short_name="Heat", color="98002e",
                               score="112", record="18-12"),
                     away=Team(id="1", abbr="ATL", name="Atlanta Hawks", short_name="Hawks", color="c8102e",
                               score="104", record="15-15"))
            summ = {"us_division": [{"name": "SOUTHEAST", "rows": [{"id": "14", "w": 17, "l": 12, "t": 0},
                                                                     {"id": "1", "w": 15, "l": 15, "t": 0}]}],
                    "us_leaders": {"14": {"points": ["Tyler Herro", "31"], "assists": ["Tyler Herro", "9"]}}}
            ctx.espn.standings = lambda lg, **k: east_standings()
            from scoreboard import premium
            wim = premium.module("whatitmeans")                # (What it means: premium)
            lines = wim.mattered_lines(ctx, g, NBA, "Miami Heat", summ) if wim else []
            sc = wim.mattered_scene(ctx, g, "x", NBA, "Miami Heat", summ, W, H) if wim else None
            for k in range(len(lines)):                 # each line in turn (3.5 s each)
                sc.draw(3.5 * k + 0.1).save(os.path.join(out, "means_%d.png" % k))
                n += 1
    finally:
        cards.hourglass = hook
    print("wrote %s (%d pictures)" % (out, n))


if __name__ == "__main__":
    main()
